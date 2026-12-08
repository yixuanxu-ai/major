"""Modal app for `major`: data prep on CPU workers, GPU benchmark, training,
evaluation. Everything durable lives on the `major-vol` Volume:

  /vol/data/<source>/{train,val}/NNN.bin|.mask   token shards
  /vol/runs/<run>/{latest,best,epoch_NNN}.pt      checkpoints + metrics.jsonl

Examples (see README.md for the full list):
  modal run modal_app.py::bench --preset needle2 --gpu H100 --batch 64
  modal run modal_app.py::prep_all --scale 1.0
  modal run --detach modal_app.py::train --gpu H100 --args "--stage pretrain ..."

Training always resumes (`--resume auto`), so a Modal timeout, preemption or
retry continues from latest.pt. Each function returns its own wall time,
which tools/spend.py turns into a cost ledger (runs/spend.jsonl).
"""
from __future__ import annotations

import json
import os
import shlex
import time

import modal

APP = "major"
VOL = modal.Volume.from_name("major-vol", create_if_missing=True, version=2)
GPU_PRICE_S = {"T4": 0.000150, "L4": 0.000206, "A10": 0.000275, "L40S": 0.000553,
               "A100-40GB": 0.000608, "A100-80GB": 0.000747, "H100": 0.001192,
               "H100!": 0.001192, "H200": 0.001386}
CPU_CORE_S, MEM_GIB_S = 0.0000131, 0.00000222

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.15.0", "numpy", "sentencepiece", "datasets", "zstandard",
                 "huggingface_hub")
    .env({"HF_HUB_DISABLE_PROGRESS_BARS": "1", "TOKENIZERS_PARALLELISM": "false",
          # Persist torch.compile artefacts so restarts/retries skip most of
          # the ~6 min compile.
          "TORCHINDUCTOR_CACHE_DIR": "/vol/cache/inductor",
          "TORCHINDUCTOR_FX_GRAPH_CACHE": "1", "TORCHINDUCTOR_AUTOGRAD_CACHE": "1"})
    .add_local_dir("assets/needle2/tokenizer", "/root/assets/needle2/tokenizer")
    .add_local_python_source("major")
)

app = modal.App(APP, image=image)


def _cost(seconds, gpu=None, cpu=0, mem_gib=0):
    c = seconds * (GPU_PRICE_S.get(gpu, 0) + cpu * CPU_CORE_S + mem_gib * MEM_GIB_S)
    return round(c, 4)


# --------------------------------------------------------------------- data

@app.function(volumes={"/vol": VOL}, cpu=2, memory=4096, timeout=6 * 3600,
              retries=modal.Retries(max_retries=3, initial_delay=10.0))
def prep(source: str, worker: int, num_workers: int, max_train_tokens: int,
         max_val_tokens: int):
    from major.data import prepare
    t0 = time.time()
    meta = f"/vol/data/{source}/{worker:03d}.json"
    if os.path.exists(meta):                     # idempotent on retry
        return {**json.load(open(meta)), "skipped": True, "seconds": 0, "cost": 0}
    st = prepare(source, "/vol/data", worker, num_workers, max_train_tokens, max_val_tokens,
                 log_every=200_000)
    VOL.commit()
    s = time.time() - t0
    return {**st, "seconds": s, "cost": _cost(s, cpu=2, mem_gib=4)}


@app.local_entrypoint()
def prep_all(total_tokens: float = 3e9, sources: str = "", val_tokens: float = 2e6,
             max_workers_per_source: int = 16):
    """Fan out data preparation: each source gets workers in proportion to
    its share of `total_tokens` (pretraining mixture), chat sources take all
    they have."""
    from major.data import SOURCES
    names = sources.split(",") if sources else [k for k, s in SOURCES.items()
                                                 if s.extract != "none"]
    calls = []
    for k in names:
        s = SOURCES[k]
        want = 10 ** 12 if s.kind == "chat" else int(total_tokens * s.weight * 1.15)
        nw = 1 if s.kind == "chat" else max(1, min(max_workers_per_source, s.n_shards,
                                                   int(want // 150e6) + 1))
        for w in range(nw):
            calls.append((k, w, nw, int(want // nw) + 1, int(val_tokens // nw) + 1))
    print(f"{len(calls)} prep tasks")
    total_cost = 0.0
    for res in prep.starmap(calls, return_exceptions=True):
        if isinstance(res, Exception):
            print("FAILED:", res)
            continue
        total_cost += res.get("cost", 0)
        print(json.dumps({k: res[k] for k in ("source", "worker", "train_tokens", "val_tokens",
                                             "seconds", "cost") if k in res}))
        _ledger({"kind": "prep", "source": res.get("source"), "worker": res.get("worker"),
                 "seconds": res.get("seconds"), "cost": res.get("cost")})
    print(f"prep cost ~${total_cost:.3f}")


# ---------------------------------------------------------------- benchmark

@app.function(volumes={"/vol": VOL}, gpu="T4", timeout=1800)
def bench(preset: str = "needle2", batch: int = 32, seq_len: int = 512, steps: int = 12,
          compile: bool = False, grad_ckpt: bool = False, qat: float = 1.0, gpu: str = "T4",
          profile: bool = False, compile_mode: str = "default"):
    import torch
    from major.config import preset as mkcfg
    from major.model import Major, build_mask
    from major.train import param_groups
    t0 = time.time()
    torch.backends.cuda.matmul.allow_tf32 = True
    dev = torch.device("cuda")
    cfg = mkcfg(preset)
    m = Major(cfg).to(dev)
    m.grad_checkpoint = grad_ckpt
    opt = torch.optim.AdamW(param_groups(m, 0.1), lr=1e-3, fused=True)
    fn = torch.compile(m.loss, dynamic=False, mode=compile_mode) if compile else m.loss
    g = torch.Generator().manual_seed(0)
    toks = torch.randint(14, 8192, (batch, seq_len + 1), generator=g)
    toks[:, ::200] = 1  # EOS boundaries -> real segment masks
    from major.data import make_batch
    b = make_batch(toks.numpy(), torch.ones_like(toks, dtype=torch.uint8).numpy(), False)
    bt = {k: torch.as_tensor(v).to(dev) for k, v in b.items()}
    mask = build_mask(bt["seg"], cfg.kv_window)
    times = []
    if qat > 0:
        qat = torch.tensor(float(qat), device=dev)   # as in training: one graph
    torch.cuda.reset_peak_memory_stats()
    for i in range(steps):
        torch.cuda.synchronize()
        t = time.time()
        with torch.autocast("cuda", dtype=torch.bfloat16):
            loss = fn(bt["tokens"], bt["targets"], bt["seg"], qat, torch.bfloat16,
                      loss_mask=bt["loss_mask"], mask=mask)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0)
        opt.step()
        opt.zero_grad(set_to_none=True)
        torch.cuda.synchronize()
        times.append(time.time() - t)
    if profile:
        from torch.profiler import profile as prof, ProfilerActivity
        with prof(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as p:
            for _ in range(2):
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    loss = fn(bt["tokens"], bt["targets"], bt["seg"], qat, torch.bfloat16,
                              loss_mask=bt["loss_mask"], mask=mask)
                loss.backward()
                opt.step()
                opt.zero_grad(set_to_none=True)
            torch.cuda.synchronize()
        print(p.key_averages().table(sort_by="cuda_time_total", row_limit=30, max_name_column_width=60))
        ev = p.key_averages()
        print("total kernels launched (2 steps):", sum(e.count for e in ev if e.device_type.name == "CUDA"))
    warm = times[min(3, steps - 1):]
    tps = batch * seq_len / (sum(warm) / len(warm))
    s = time.time() - t0
    out = {"compile_mode": compile_mode, "gpu": gpu, "preset": preset, "params_M": m.num_params() / 1e6, "batch": batch,
           "seq_len": seq_len, "compile": compile, "grad_ckpt": grad_ckpt, "qat": float(qat),
           "tok_s": tps, "step_s": sum(warm) / len(warm), "first_step_s": times[0],
           "peak_mem_GB": torch.cuda.max_memory_allocated() / 1e9, "loss": float(loss.detach()),
           "usd_per_1B_tokens": GPU_PRICE_S.get(gpu, 0) * 1e9 / tps,
           "seconds": s, "cost": _cost(s, gpu)}
    print(json.dumps(out))
    return out


@app.local_entrypoint()
def bench_run(gpu: str = "T4", preset: str = "needle2", batch: int = 32, seq_len: int = 512,
              compile: bool = False, grad_ckpt: bool = False, qat: float = 1.0, steps: int = 12,
              profile: bool = False, compile_mode: str = "default"):
    f = bench.with_options(gpu=gpu)
    r = f.remote(preset, batch, seq_len, steps, compile, grad_ckpt, qat, gpu, profile,
                 compile_mode)
    _ledger({"kind": "bench", **r})
    print(json.dumps(r, indent=1))


# -------------------------------------------------------------------- train

@app.function(volumes={"/vol": VOL}, gpu="H100", timeout=24 * 3600,
              retries=modal.Retries(max_retries=0, initial_delay=15.0, backoff_coefficient=1.0))
def train(args: str, gpu: str = "H100"):
    from major import train as T
    t0 = time.time()
    argv = shlex.split(args)
    if "--resume" not in argv:
        argv += ["--resume", "auto"]      # retries / preemption resume from latest.pt
    res = T.main(argv, commit=VOL.commit)
    VOL.commit()
    s = time.time() - t0
    return {**res, "seconds": s, "cost": _cost(s, gpu)}


@app.local_entrypoint()
def train_run(args: str, gpu: str = "H100", timeout_h: float = 24):
    f = train.with_options(gpu=gpu, timeout=int(timeout_h * 3600))
    r = f.remote(args, gpu)
    _ledger({"kind": "train", "gpu": gpu, "args": args, **r})
    print(json.dumps(r, indent=1))


# --------------------------------------------------------------------- eval

@app.function(volumes={"/vol": VOL}, gpu="T4", timeout=3 * 3600)
def evaluate(run: str, ckpt: str = "best", data: str = "/vol/data", out: str = "",
             gpu: str = "T4", seq_len: int = 512):
    from major import evals
    t0 = time.time()
    VOL.reload()
    res = evals.run_all(f"/vol/runs/{run}", ckpt, data, out or f"/vol/runs/{run}/eval_{ckpt}",
                        seq_len=seq_len)
    VOL.commit()
    s = time.time() - t0
    return {**res, "seconds": s, "cost": _cost(s, gpu)}


@app.local_entrypoint()
def eval_run(run: str, ckpt: str = "best", gpu: str = "T4", seq_len: int = 512):
    r = evaluate.with_options(gpu=gpu).remote(run, ckpt, "/vol/data", "", gpu, seq_len)
    _ledger({"kind": "eval", "run": run, "ckpt": ckpt, "gpu": gpu,
             "seconds": r.get("seconds"), "cost": r.get("cost")})
    print(json.dumps({k: v for k, v in r.items() if k != "samples"}, indent=1))


# ---------------------------------------------------------------- utilities

def _ledger(rec):
    os.makedirs("runs", exist_ok=True)
    rec = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), **rec}
    with open("runs/spend.jsonl", "a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


# ------------------------------------------------- teacher-synthesised chat

vllm_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("vllm", "sentencepiece", "numpy", "datasets", "zstandard")
    .env({"HF_HUB_DISABLE_PROGRESS_BARS": "1"})
    .add_local_dir("assets/needle2/tokenizer", "/root/assets/needle2/tokenizer")
    .add_local_dir("evals", "/root/evals")
    .add_local_python_source("major")
)


@app.function(image=vllm_image, volumes={"/vol": VOL}, gpu="L4", timeout=2 * 3600)
def synth(n: int = 8000, teacher: str = "Qwen/Qwen2.5-7B-Instruct", seed: int = 0,
          gpu: str = "L4", mode: str = "chat"):
    """Generate small-talk / simple Q&A conversations with a teacher model and
    write them as the `chat_synth` source (same filters, hold-out and format
    as the other chat data)."""
    import os
    from vllm import LLM, SamplingParams
    from major import synth as S
    from major.data import ShardWriter, doc_hash, fit_chat, reject_reason
    from major.tokenizer import Tokenizer
    t0 = time.time()
    llm = LLM(teacher, dtype="bfloat16", max_model_len=2048, gpu_memory_utilization=0.9)
    prompts = {"followup": S.build_followup_prompts, "knowledge": S.build_knowledge_prompts}.get(
        mode, S.build_prompts)(n, seed)
    source_name = {"followup": "chat_followup" if seed == 0 else f"chat_followup{seed}",
                   "knowledge": "chat_knowledge"}.get(mode, "chat_synth")
    outs = llm.chat([p["messages"] for p in prompts],
                    SamplingParams(temperature=0.9, top_p=0.95, max_tokens=400, seed=seed))
    evalp = [l.strip() for l in open("/root/evals/prompts_100.txt")
             if l.strip() and not l.startswith("#")]
    tok = Tokenizer()
    base = f"/vol/data/{source_name}"
    tr = ShardWriter(f"{base}/train/000", True)
    va = ShardWriter(f"{base}/val/000", True)
    st = {"generated": n, "parse_fail": 0, "contaminated": 0, "filtered": 0, "too_long": 0,
          "dup": 0, "train_docs": 0, "val_docs": 0}
    seen = set()
    samples = []
    for o in outs:
        conv = S.parse(o.outputs[0].text)
        if not conv:
            st["parse_fail"] += 1
            continue
        if S.contaminated(conv[0][1], evalp):
            st["contaminated"] += 1
            continue
        if any(reject_reason(t, 0.12, 1) for _, t in conv):
            st["filtered"] += 1
            continue
        h = doc_hash("\n".join(t for _, t in conv))
        if h in seen:
            st["dup"] += 1
            continue
        seen.add(h)
        fit = fit_chat(tok, conv)
        if fit is None:
            st["too_long"] += 1
            continue
        is_val = h % 100 < 3
        (va if is_val else tr).write(*fit)
        st["val_docs" if is_val else "train_docs"] += 1
        if len(samples) < 30:
            samples.append(conv)
    tr.close()
    va.close()
    st.update(train_tokens=tr.n, val_tokens=va.n, source=source_name, worker=0,
              teacher=teacher)
    json.dump(st, open(f"{base}/000.json", "w"), indent=1)
    json.dump(samples, open(f"{base}/samples.json", "w"), indent=1)
    with open(f"{base}/raw_outputs.jsonl", "w") as f:       # for re-parsing later
        for o in outs:
            f.write(json.dumps(o.outputs[0].text) + "\n")
    VOL.commit()
    s = time.time() - t0
    return {**st, "samples": samples[:8], "seconds": s, "cost": _cost(s, gpu)}


@app.local_entrypoint()
def synth_run(n: int = 8000, teacher: str = "Qwen/Qwen2.5-7B-Instruct", gpu: str = "L4",
              mode: str = "chat", seed: int = 0):
    r = synth.with_options(gpu=gpu).remote(n, teacher, seed, gpu, mode)
    _ledger({"kind": "synth", "gpu": gpu, "n": n, "seconds": r.get("seconds"),
             "cost": r.get("cost")})
    print(json.dumps(r, indent=1))


@app.function(image=vllm_image, volumes={"/vol": VOL}, gpu="L4", timeout=2 * 3600)
def synth_cont(n_cont: int = 17000, n_fact: int = 6000, teacher: str = "Qwen/Qwen2.5-7B-Instruct", seed: int = 0, gpu: str = "L4"):
    """E18: teacher chats that keep a thread going + simple facts inside chats. Writes only the raw teacher outputs (filtering and plans happen locally)."""
    from vllm import LLM, SamplingParams
    from major import synth as S
    t0 = time.time()
    llm = LLM(teacher, dtype="bfloat16", max_model_len=2048, gpu_memory_utilization=0.9)
    P = S.build_continue_prompts(n_cont, seed) + S.build_factchat_prompts(n_fact, seed)
    outs = llm.chat([p["messages"] for p in P], SamplingParams(temperature=0.85, top_p=0.95, max_tokens=420, seed=seed))
    os.makedirs("/vol/synth", exist_ok=True)
    with open("/vol/synth/cont_raw.jsonl", "w") as f:
        for i, (p, o) in enumerate(zip(P, outs)):
            f.write(json.dumps({"i": i, "mode": "cont" if i < n_cont else "fact", "prompt": p["messages"][1]["content"], "text": o.outputs[0].text}) + "\n")
    VOL.commit()
    s = time.time() - t0
    return {"n": len(P), "seconds": s, "cost": _cost(s, gpu)}


@app.local_entrypoint()
def synth_cont_run(n_cont: int = 17000, n_fact: int = 6000, gpu: str = "L4"):
    r = synth_cont.with_options(gpu=gpu).remote(n_cont, n_fact, "Qwen/Qwen2.5-7B-Instruct", 0, gpu)
    _ledger({"kind": "synth_cont", "gpu": gpu, "n": r["n"], "seconds": r["seconds"], "cost": r["cost"]})
    print(json.dumps(r, indent=1))


# --------------------------------------------- benchmark Major against other small models (zero-shot, one protocol)

bench_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.15.0", "numpy", "sentencepiece", "datasets", "zstandard", "huggingface_hub", "transformers", "accelerate")
    .env({"HF_HUB_DISABLE_PROGRESS_BARS": "1", "TOKENIZERS_PARALLELISM": "false"})
    .add_local_dir("assets/needle2/tokenizer", "/root/assets/needle2/tokenizer")
    .add_local_python_source("major")
    .add_local_file("tools/bench_lm.py", "/root/tools/bench_lm.py")
)


@app.function(image=bench_image, volumes={"/vol": VOL}, gpu="L4", timeout=3 * 3600)
def lm_bench(hf: str, majors: str, tasks: str, gpu: str = "L4", out: str = "results"):
    """hf: comma list of HF ids. majors: comma list name=/vol/runs/.../ckpt.pt. Writes /vol/runs/bench/results.json."""
    import subprocess
    t0 = time.time()
    VOL.reload()
    os.makedirs("/vol/runs/bench", exist_ok=True)
    cmd = ["python", "/root/tools/bench_lm.py", "--tasks", tasks, "--out", f"/vol/runs/bench/{out}.json", "--bs", "64"]
    for m in filter(None, hf.split(",")):
        cmd += ["--hf", m]
    for m in filter(None, majors.split(",")):
        cmd += ["--major", m]
    r = subprocess.run(cmd, cwd="/root", env={**os.environ, "PYTHONPATH": "/root"})
    VOL.commit()
    s = time.time() - t0
    return {"rc": r.returncode, "seconds": s, "cost": _cost(s, gpu)}


@app.local_entrypoint()
def bench_models(hf: str = "openai-community/gpt2,EleutherAI/pythia-160m,HuggingFaceTB/SmolLM2-135M,LiquidAI/LFM2-350M,Qwen/Qwen2.5-0.5B",
                 majors: str = "major-base=/vol/runs/m45_pt3/latest.pt,major-v2=/vol/runs/m45_sft2/latest.pt,major-v4=/vol/runs/m45_sft5a/latest.pt",
                 tasks: str = "arc_easy,arc_challenge,piqa,hellaswag", out: str = "results", timeout_h: float = 3):
    r = lm_bench.with_options(timeout=int(timeout_h * 3600)).remote(hf, majors, tasks, "L4", out)
    _ledger({"kind": "bench", "gpu": "L4", **r})
    print(json.dumps(r, indent=1))
