"""Training loop for `major`: pretraining and chat SFT, with QAT, atomic
checkpoints and exact resume.

  python -m major.train --stage pretrain --preset tiny --data runs/data_local \
      --run runs/tiny --total-tokens 2e6 --batch 8 --seq-len 256

Checkpoints (in --run):
  latest.pt          every --save-minutes and at every epoch and on SIGTERM
  best.pt            lowest validation loss so far
  epoch_NNN.pt       every --epoch-tokens tokens
Each holds model, optimizer, LR scheduler, grad scaler, RNG states, step,
tokens seen, QAT state, data-loader position, model config and run args.
Writes are atomic (tmp file + os.replace), followed by an optional
`commit` hook (Modal Volume commit).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import signal
import time

import numpy as np
import torch

from .config import ModelConfig, preset
from .data import SOURCES, ChatPacker, MixtureLoader, TokenSource, make_batch
from .model import Major, build_mask


# ----------------------------------------------------------------- schedule

def decay_start(a):
    return int(a.total_tokens * (1 - a.decay_frac))


def lr_at(tokens, a):
    """Linear warmup, then
      cosine: cosine decay to min_lr_frac * lr over the rest of training;
      wsd:    constant LR, then a cosine-shaped cooldown over the final
              decay_frac of total_tokens. The pre-cooldown checkpoint
              (predecay.pt) lets a later run continue with a larger budget."""
    if tokens < a.warmup_tokens:
        return a.lr * max(tokens, 1) / a.warmup_tokens
    if a.schedule == "wsd":
        start = decay_start(a)
        if tokens < start:
            return a.lr
        p = min(1.0, (tokens - start) / max(1, a.total_tokens - start))
    else:
        p = min(1.0, (tokens - a.warmup_tokens) / max(1, a.total_tokens - a.warmup_tokens))
    return a.lr * (a.min_lr_frac + (1 - a.min_lr_frac) * 0.5 * (1 + math.cos(math.pi * p)))


def qat_mix_at(tokens, a):
    """QAT mixing weight: 0 before qat_start, linear ramp, then 1."""
    if a.qat_ramp_tokens < 0:
        return 0.0                     # full-precision run
    if tokens < a.qat_start_tokens:
        return 0.0
    if a.qat_ramp_tokens == 0:
        return 1.0
    return min(1.0, (tokens - a.qat_start_tokens) / a.qat_ramp_tokens)


# ------------------------------------------------------------------ params

NO_DECAY_KEYS = ("embedding", "tables", "norm", "d1", "d2", "d3", "attn_gate", "taps",
                 "mhc_a_", "mhc_b_", "pre_hada")


def param_groups(model, wd):
    decay, no_decay = [], []
    for name, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if p.dim() < 2 or any(k in name for k in NO_DECAY_KEYS):
            no_decay.append(p)
        else:
            decay.append(p)
    return [{"params": decay, "weight_decay": wd}, {"params": no_decay, "weight_decay": 0.0}]


# ------------------------------------------------------------- checkpoints

def rng_state():
    st = {"python": random.getstate(), "numpy": np.random.get_state(),
          "torch": torch.get_rng_state()}
    if torch.cuda.is_available():
        st["cuda"] = torch.cuda.get_rng_state_all()
    return st


def set_rng_state(st):
    random.setstate(st["python"])
    np.random.set_state(st["numpy"])
    torch.set_rng_state(st["torch"])
    if "cuda" in st and torch.cuda.is_available():
        torch.cuda.set_rng_state_all(st["cuda"])


def atomic_save(obj, path):
    tmp = path + ".tmp"
    torch.save(obj, tmp)
    with open(tmp, "rb") as f:
        os.fsync(f.fileno())
    os.replace(tmp, path)


def resolve_resume(run, spec):
    """'latest' | 'best' | 'epoch=N' | 'auto' (latest if it exists) | path | 'none'."""
    if not spec or spec == "none":
        return None
    if spec == "auto":
        p = os.path.join(run, "latest.pt")
        return p if os.path.exists(p) else None
    if spec in ("latest", "best"):
        p = os.path.join(run, f"{spec}.pt")
    elif spec.startswith("epoch="):
        p = os.path.join(run, f"epoch_{int(spec.split('=')[1]):03d}.pt")
    else:
        p = spec
    if not os.path.exists(p):
        raise FileNotFoundError(f"--resume {spec}: {p} not found")
    return p


# ---------------------------------------------------------------- evaluation

@torch.no_grad()
def eval_val(model, a, device, quant, dtype, sources, rows=None):
    """Mean validation loss per source on a fixed slice of each held-out set."""
    model.eval()
    rows = rows or a.val_rows
    out = {}
    for k in sources:
        try:
            src = TokenSource(a.data, k, "val")
        except (FileNotFoundError, ValueError):                 # a source with no held-out file (or an empty one)
            continue
        L = a.seq_len + 1
        n = min(rows, max(1, src.total // L))
        tot, cnt = 0.0, 0
        for s in range(0, n, a.batch):
            m = min(a.batch, n - s)
            toks = np.zeros((m, L), np.int64)
            masks = np.ones((m, L), np.uint8)
            for i in range(m):
                toks[i], masks[i] = src.read((s + i) * (L - 1), L)
            chat = SOURCES[k].kind == "chat"
            b = make_batch(toks, masks, use_mask=chat and a.stage == "sft")
            bt = {kk: torch.as_tensor(v, device=device) for kk, v in b.items()}
            with autocast(device, dtype):
                ls, c = model.loss(bt["tokens"], bt["targets"], bt["seg"], quant, dtype,
                                   loss_mask=bt["loss_mask"],
                                   mask=build_mask(bt["seg"], model.cfg.kv_window),
                                   reduction="sum")
            tot += float(ls)
            cnt += int(c)
        out[k] = tot / max(1, cnt)
    model.train()
    return out


def autocast(device, dtype):
    if device.type == "cuda" and dtype != torch.float32:
        return torch.autocast("cuda", dtype=dtype)
    return torch.autocast("cpu", enabled=False)


# --------------------------------------------------------------------- main

def build_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["pretrain", "sft"], default="pretrain")
    ap.add_argument("--preset", default="needle2")
    ap.add_argument("--config-json", default="", help="override model config fields (JSON)")
    ap.add_argument("--data", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--mixture", default="", help="JSON source->weight (pretrain) or "
                    "source->repeats (sft); default from data.SOURCES")
    ap.add_argument("--total-tokens", type=float, required=True)
    ap.add_argument("--epoch-tokens", type=float, default=500e6)
    ap.add_argument("--batch", type=int, default=64, help="rows per micro-batch")
    ap.add_argument("--accum", type=int, default=1)
    ap.add_argument("--seq-len", type=int, default=512)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--min-lr-frac", type=float, default=0.1)
    ap.add_argument("--warmup-tokens", type=float, default=20e6)
    ap.add_argument("--schedule", choices=["wsd", "cosine"], default="wsd")
    ap.add_argument("--decay-frac", type=float, default=0.2,
                    help="wsd: fraction of total_tokens spent in the cooldown")
    ap.add_argument("--override-total", action="store_true",
                    help="on resume, take --total-tokens/--schedule from the command "
                         "line (continuing a run with a larger budget)")
    ap.add_argument("--wd", type=float, default=0.1)
    ap.add_argument("--beta2", type=float, default=0.95)
    ap.add_argument("--clip", type=float, default=1.0)
    ap.add_argument("--qat-start-tokens", type=float, default=0)
    ap.add_argument("--qat-ramp-tokens", type=float, default=0,
                    help="<0 disables QAT (full-precision run)")
    ap.add_argument("--qat-kv8", action="store_true",
                    help="simulate the engine's int8 KV cache during training "
                         "(Needle 2: 'the cache itself is trained with QAT')")
    ap.add_argument("--decay-mixture", default="",
                    help="pretrain: JSON source->weight used during the WSD cooldown "
                         "(Needle 2-style data-distribution shift toward chat/Q&A)")
    ap.add_argument("--dtype", default="bf16", choices=["bf16", "fp16", "fp32"], help="fp16 (with loss scaling) for GPUs without BF16, such as a T4")
    ap.add_argument("--compile", action="store_true")
    ap.add_argument("--grad-ckpt", action="store_true")
    ap.add_argument("--init-from", default="", help="weights-only init (e.g. SFT from pretrain)")
    ap.add_argument("--resume", default="auto")
    ap.add_argument("--save-minutes", type=float, default=20)
    ap.add_argument("--eval-tokens", type=float, default=100e6)
    ap.add_argument("--val-rows", type=int, default=64)
    ap.add_argument("--log-steps", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--stop-after-steps", type=int, default=0,
                    help="exit (without a final save) after N steps: kill/resume testing")
    ap.add_argument("--max-minutes", type=float, default=0,
                    help="save and exit cleanly after this wall time")
    return ap.parse_args(argv)


def main(argv=None, commit=None):
    a = build_args(argv)
    a.total_tokens, a.epoch_tokens = int(a.total_tokens), int(a.epoch_tokens)
    a.warmup_tokens, a.eval_tokens = int(a.warmup_tokens), int(a.eval_tokens)
    a.qat_start_tokens, a.qat_ramp_tokens = int(a.qat_start_tokens), int(a.qat_ramp_tokens)
    os.makedirs(a.run, exist_ok=True)
    commit = commit or (lambda: None)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    dtype = {"bf16": torch.bfloat16, "fp16": torch.float16}.get(a.dtype, torch.float32) if device.type == "cuda" else torch.float32
    if device.type == "cuda":
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True

    ckpt_path = resolve_resume(a.run, a.resume)
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False) if ckpt_path else None

    if ckpt:
        cfg = ModelConfig.from_dict(ckpt["config"])
    else:
        cfg = preset(a.preset, **(json.loads(a.config_json) if a.config_json else {}))
    torch.manual_seed(a.seed)
    model = Major(cfg)
    if a.init_from and not ckpt:
        init = torch.load(a.init_from, map_location="cpu", weights_only=False)
        model.load_state_dict(init["model"])
        print(f"init weights from {a.init_from}")
    model.to(device)
    model.grad_checkpoint = a.grad_ckpt
    model.set_kv8(bool(a.qat_kv8))

    opt = torch.optim.AdamW(param_groups(model, a.wd), lr=a.lr, betas=(0.9, a.beta2),
                            eps=1e-8, fused=device.type == "cuda")
    # LR is a pure function of tokens seen; the LambdaLR factor is updated
    # each step and saved for completeness.
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda _: 1.0)
    scaler = torch.amp.GradScaler(enabled=dtype == torch.float16, init_scale=2.0 ** 12, growth_interval=500)  # BF16 needs no loss scaling

    if ckpt and not a.override_total:
        # A plain resume keeps the schedule it was started with.
        for k in ("total_tokens", "schedule", "decay_frac", "warmup_tokens", "lr",
                  "min_lr_frac", "qat_start_tokens", "qat_ramp_tokens"):
            if k in ckpt["args"]:
                setattr(a, k, ckpt["args"][k])

    if a.stage == "pretrain":
        weights = json.loads(a.mixture) if a.mixture else \
            {k: s.weight for k, s in SOURCES.items() if s.weight > 0}
        weights = {k: w for k, w in weights.items()
                   if os.path.isdir(os.path.join(a.data, k, "train"))}
        decay_weights = {k: w for k, w in json.loads(a.decay_mixture).items()
                         if k in weights} if a.decay_mixture else None
        loader = MixtureLoader(a.data, weights, a.batch, a.seq_len, seed=a.seed)
        val_sources = list(weights)
    else:
        reps = json.loads(a.mixture) if a.mixture else \
            {k: 1 for k, s in SOURCES.items() if s.kind == "chat"}
        reps = {k: r for k, r in reps.items() if os.path.isdir(os.path.join(a.data, k, "train"))}
        loader = ChatPacker(a.data, reps, a.batch, a.seq_len, seed=a.seed)
        val_sources = list(reps)
        decay_weights = None

    step, tokens, best_val, epoch_done = 0, 0, float("inf"), 0
    if ckpt:
        model.load_state_dict(ckpt["model"])
        opt.load_state_dict(ckpt["optimizer"])
        sched.load_state_dict(ckpt["scheduler"])
        scaler.load_state_dict(ckpt["scaler"])
        loader.load_state_dict(ckpt["loader"])
        set_rng_state(ckpt["rng"])
        step, tokens = ckpt["step"], ckpt["tokens_seen"]
        best_val, epoch_done = ckpt.get("best_val", best_val), ckpt.get("epoch", 0)
        print(f"resumed {ckpt_path}: step {step} tokens {tokens} "
              f"qat {ckpt.get('qat_mix')} loader {loader.state_dict()}", flush=True)
        del ckpt

    nparams = model.num_params()
    print(f"model {nparams/1e6:.2f}M params  device {device}  dtype {dtype}", flush=True)
    with open(os.path.join(a.run, "args.json"), "w") as f:
        json.dump({**vars(a), "config": cfg.to_dict(), "params": nparams}, f, indent=1)

    loss_fn = model.loss
    if a.compile:
        loss_fn = torch.compile(model.loss, dynamic=False)

    def save(kind, val=None):
        obj = {"model": model.state_dict(), "optimizer": opt.state_dict(),
               "scheduler": sched.state_dict(), "scaler": scaler.state_dict(),
               "rng": rng_state(), "step": step, "tokens_seen": tokens,
               "qat_mix": qat_mix_at(tokens, a), "loader": loader.state_dict(),
               "config": cfg.to_dict(), "args": vars(a), "best_val": best_val,
               "epoch": epoch_done, "val": val, "time": time.time()}
        paths = {"latest": ["latest.pt"], "best": ["best.pt"],
                 "predecay": ["predecay.pt", "latest.pt"],
                 "epoch": [f"epoch_{epoch_done:03d}.pt", "latest.pt"]}[kind]
        for p in paths:
            atomic_save(obj, os.path.join(a.run, p))
        commit()
        print(f"saved {kind} {paths} at step {step} tokens {tokens}", flush=True)

    stop = {"flag": False}

    def on_term(signum, _frame):
        print(f"signal {signum}: saving and exiting", flush=True)
        stop["flag"] = True
    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)

    metrics_f = open(os.path.join(a.run, "metrics.jsonl"), "a")
    tok_per_step = a.batch * a.seq_len * a.accum
    t_save = time.time()
    t_start = time.time()
    t_log, tok_log = time.time(), tokens
    next_eval = (tokens // a.eval_tokens + 1) * a.eval_tokens
    model.train()
    steps_this_run = skipped = 0

    predecay_saved = tokens >= decay_start(a) or a.schedule != "wsd"
    while tokens < a.total_tokens:
        if not predecay_saved and tokens + tok_per_step > decay_start(a):
            save("predecay")       # last checkpoint before the cooldown
            predecay_saved = True
        if decay_weights and tokens >= decay_start(a) and loader.phase != "decay":
            loader.set_weights(decay_weights, phase="decay")
            print(f"cooldown mixture: {loader.weights}", flush=True)
        lr = lr_at(tokens, a)
        mix = qat_mix_at(tokens, a)
        # QAT runs pass the mix as a tensor at every step (0 -> ramp -> 1), so
        # torch.compile builds ONE graph. Exact deployment numerics (int8 KV,
        # FP16 rounding of small tensors) are applied in evaluation/export.
        quant = torch.tensor(mix, device=device) if a.qat_ramp_tokens >= 0 else 0.0
        for g in opt.param_groups:
            g["lr"] = lr
        opt.zero_grad(set_to_none=True)
        loss_acc = 0.0
        for _ in range(a.accum):
            b = loader.next()
            bt = {k: torch.as_tensor(v).to(device, non_blocking=True) for k, v in b.items()}
            mask = build_mask(bt["seg"], cfg.kv_window)
            with autocast(device, dtype):
                loss = loss_fn(bt["tokens"], bt["targets"], bt["seg"], quant, dtype,
                               loss_mask=bt["loss_mask"], mask=mask)
            scaler.scale(loss / a.accum).backward()
            loss_acc += float(loss.detach()) / a.accum
        scaler.unscale_(opt)
        gnorm = float(torch.nn.utils.clip_grad_norm_(model.parameters(), a.clip))
        overflow = scaler.is_enabled() and math.isfinite(loss_acc) and not math.isfinite(gnorm)    # FP16: the scaler skips this step and lowers the scale
        skipped = skipped + 1 if overflow else 0
        if not math.isfinite(loss_acc) or (not math.isfinite(gnorm) and (not overflow or skipped > 20)):
            raise RuntimeError(f"non-finite loss/grad at step {step}: {loss_acc} {gnorm}")
        scaler.step(opt)
        scaler.update()
        sched.step()
        step += 1
        steps_this_run += 1
        tokens += tok_per_step

        if step % a.log_steps == 0:
            now = time.time()
            tps = (tokens - tok_log) / max(1e-9, now - t_log)
            rec = {"step": step, "tokens": tokens, "loss": loss_acc, "lr": lr, "qat": mix,
                   "gnorm": gnorm, "tok_s": tps, "time": now}
            metrics_f.write(json.dumps(rec) + "\n")
            metrics_f.flush()
            print(f"step {step} tok {tokens/1e6:.1f}M loss {loss_acc:.4f} lr {lr:.2e} "
                  f"qat {mix:.2f} gn {gnorm:.2f} {tps/1e3:.1f}k tok/s", flush=True)
            t_log, tok_log = now, tokens

        if tokens >= next_eval or tokens >= a.total_tokens:
            next_eval += a.eval_tokens
            val = eval_val(model, a, device, mix if mix in (0.0, 1.0) else 1.0, dtype, val_sources)
            vmean = float(np.mean(list(val.values()))) if val else float("nan")
            rec = {"step": step, "tokens": tokens, "val": val, "val_mean": vmean, "qat": mix}
            metrics_f.write(json.dumps(rec) + "\n")
            metrics_f.flush()
            print(f"val @ {tokens/1e6:.1f}M: mean {vmean:.4f} " +
                  " ".join(f"{k}={v:.3f}" for k, v in val.items()), flush=True)
            if vmean < best_val:
                best_val = vmean
                save("best", val)

        if tokens // a.epoch_tokens > epoch_done:
            epoch_done = tokens // a.epoch_tokens
            save("epoch")
            t_save = time.time()
        elif time.time() - t_save > a.save_minutes * 60:
            save("latest")
            t_save = time.time()

        if a.stop_after_steps and steps_this_run >= a.stop_after_steps:
            print(f"stop-after-steps {a.stop_after_steps}: exiting without saving", flush=True)
            metrics_f.close()
            return {"step": step, "tokens": tokens, "stopped": True}
        if stop["flag"] or (a.max_minutes and time.time() - t_start > a.max_minutes * 60):
            save("latest")
            metrics_f.close()
            return {"step": step, "tokens": tokens, "stopped": True}

    save("latest")
    metrics_f.close()
    return {"step": step, "tokens": tokens, "stopped": False, "best_val": best_val}


if __name__ == "__main__":
    main()
