#!/usr/bin/env python3
"""Zero-shot multiple-choice benchmarks, one protocol for every model (the lm-evaluation-harness recipe, re-implemented):
score each answer choice by the log-likelihood of its text after the question; pick the best (acc) and the best per character (acc_norm).
  arc_easy / arc_challenge  (ARC test sets)   prompt "Question: {q}\\nAnswer:"           acc_norm
  piqa                      (validation)      prompt "Question: {goal}\\nAnswer:"        acc_norm
  hellaswag                 (validation)      activity label + context, 4 endings       acc_norm
Major is scored with its deployed numerics (2-bit weights, int8 KV); the others in fp32. Full test sets; stderr = binomial.
  python tools/bench_lm.py --hf gpt2 --hf Qwen/Qwen2.5-0.5B --major name=/path/to/ckpt.pt --out results.json
"""
import argparse, json, math, re, sys, os, time
import torch
import torch.nn.functional as F
from datasets import load_dataset

TASKS = ("arc_easy", "arc_challenge", "piqa", "hellaswag")


def hs_pre(t):
    t = t.strip().replace(" [title]", ". ")
    return re.sub(r"\s+", " ", re.sub(r"\[.*?\]", "", t))


def load_task(name):
    """-> list of (context, [continuations], gold_index, [choice_texts_for_length_norm])"""
    out = []
    if name in ("arc_easy", "arc_challenge"):
        d = load_dataset("allenai/ai2_arc", "ARC-Easy" if name == "arc_easy" else "ARC-Challenge", split="test")
        for r in d:
            labels = r["choices"]["label"]; texts = r["choices"]["text"]
            if r["answerKey"] not in labels:
                continue
            out.append((f"Question: {r['question']}\nAnswer:", [" " + t for t in texts], labels.index(r["answerKey"]), texts))
    elif name == "piqa":
        d = load_dataset("ybisk/piqa", split="validation", revision="refs/convert/parquet")
        for r in d:
            out.append((f"Question: {r['goal']}\nAnswer:", [" " + r["sol1"], " " + r["sol2"]], int(r["label"]), [r["sol1"], r["sol2"]]))
    elif name == "hellaswag":
        d = load_dataset("Rowan/hellaswag", split="validation")
        for r in d:
            ctx = r["ctx_a"] + " " + r["ctx_b"].capitalize()
            ends = [hs_pre(e) for e in r["endings"]]
            out.append((hs_pre(r["activity_label"] + ": " + ctx), [" " + e for e in ends], int(r["label"]), ends))
    return out


class HF:
    def __init__(self, mid, dev):
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.tok = AutoTokenizer.from_pretrained(mid)
        self.m = AutoModelForCausalLM.from_pretrained(mid, torch_dtype=torch.float32).to(dev).eval()
        self.dev = dev
        self.n_params = sum(p.numel() for p in self.m.parameters())

    def enc(self, s):
        return self.tok(s)["input_ids"]

    @torch.no_grad()
    def logits(self, ids):                       # ids: LongTensor (B, T) on dev
        return self.m(input_ids=ids).logits.float()


class Major:
    def __init__(self, ckpt, dev):
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from major.config import ModelConfig
        from major.model import Major as M
        from major.tokenizer import Tokenizer
        ck = torch.load(ckpt, map_location="cpu", weights_only=False)
        self.m = M(ModelConfig.from_dict(ck["config"])); self.m.load_state_dict(ck["model"]); self.m.eval().to(dev); self.m.set_kv8(True)
        self.t = Tokenizer(); self.dev = dev; self.n_params = 43.36e6

    def enc(self, s):
        return self.t.encode(s)

    @torch.no_grad()
    def logits(self, ids):
        return self.m(ids, quant=1.0).float()    # deployed numerics: 2-bit weights, int8 KV


def split_enc(model, ctx, cont):
    """lm-eval style: tokens of context+continuation minus tokens of the context alone."""
    c = model.enc(ctx); w = model.enc(ctx + cont)
    n = len(c) if w[:len(c)] == c else max(1, len(w) - len(model.enc(cont.strip())))
    return w[:n], w[n:]


@torch.no_grad()
def run_task(model, name, bs=64, limit=None):
    items = load_task(name)[:limit]
    reqs = []                                    # (item, choice, ctx_ids, cont_ids)
    for i, (ctx, conts, gold, texts) in enumerate(items):
        for j, cont in enumerate(conts):
            c, k = split_enc(model, ctx, cont)
            reqs.append((i, j, (c + k)[-512:], len(k)))
    order = sorted(range(len(reqs)), key=lambda x: len(reqs[x][2]))
    ll = [0.0] * len(reqs)
    for s in range(0, len(order), bs):
        b = [reqs[x] for x in order[s:s + bs]]
        T = max(len(r[2]) for r in b)
        ids = torch.zeros(len(b), T, dtype=torch.long)
        for q, r in enumerate(b):
            ids[q, :len(r[2])] = torch.tensor(r[2])
        lg = F.log_softmax(model.logits(ids.to(model.dev)), -1).cpu()
        for q, r in enumerate(b):
            L, kn = len(r[2]), r[3]
            tgt = torch.tensor(r[2][L - kn:])
            ll[order[s + q]] = float(lg[q, L - kn - 1:L - 1].gather(1, tgt[:, None]).sum())
    acc = accn = 0
    p = 0
    for i, (ctx, conts, gold, texts) in enumerate(items):
        sc = ll[p:p + len(conts)]; p += len(conts)
        acc += int(max(range(len(sc)), key=lambda j: sc[j]) == gold)
        accn += int(max(range(len(sc)), key=lambda j: sc[j] / max(1, len(texts[j]))) == gold)
    n = len(items)
    se = lambda a: math.sqrt((a / n) * (1 - a / n) / n)
    return {"n": n, "acc": acc / n, "acc_norm": accn / n, "acc_stderr": se(acc), "acc_norm_stderr": se(accn)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--hf", action="append", default=[]); ap.add_argument("--major", action="append", default=[], help="name=path")
    ap.add_argument("--tasks", default=",".join(TASKS)); ap.add_argument("--out", default="bench_results.json"); ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--bs", type=int, default=64)
    a = ap.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    res = json.load(open(a.out)) if os.path.exists(a.out) else {}
    jobs = [(m, "hf") for m in a.hf] + [(m, "major") for m in a.major]
    for ident, kind in jobs:
        name, path = (ident.split("=", 1) if kind == "major" else (ident, ident))
        t0 = time.time()
        model = HF(path, dev) if kind == "hf" else Major(path, dev)
        res[name] = {"params": model.n_params, "kind": kind}
        for task in a.tasks.split(","):
            res[name][task] = run_task(model, task, a.bs, a.limit)
            print(f"{name:28s} {task:14s} acc_norm {res[name][task]['acc_norm']*100:5.1f} +-{res[name][task]['acc_norm_stderr']*100:.1f}  acc {res[name][task]['acc']*100:5.1f}  n={res[name][task]['n']}  ({time.time()-t0:.0f}s)", flush=True)
            json.dump(res, open(a.out, "w"), indent=1)
        del model; torch.cuda.empty_cache()
