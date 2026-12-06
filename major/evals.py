"""Stage evaluation for `major`.

  python -m major.evals --run runs/x --ckpt best --data runs/data_local --out runs/x/eval

Produces in --out:
  val.json        validation loss per source, full precision and Q2
  replies.jsonl   the 100 fixed prompts, FP and Q2 replies (engine sampler)
  replies.md      the same, as a table for reading
  summary.json    val means, repetition rate, runaway rate, mean length
"""
from __future__ import annotations

import argparse
import json
import os
import time

import numpy as np
import torch

from .config import ModelConfig
from .data import SOURCES, TokenSource, make_batch
from .model import Major, build_mask
from .sample import SampleParams, chat
from .tokenizer import Tokenizer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROMPTS = os.path.join(ROOT, "evals", "prompts_100.txt")
EVAL_PARAMS = SampleParams(temperature=0.3, top_p=0.9, top_k=40, rep_penalty=1.15,
                           rep_window=64, max_new=96, seed=1234567)


def load_prompts(path=PROMPTS):
    return [l.rstrip("\n") for l in open(path) if l.strip() and not l.startswith("#")]


def load_model(path, device):
    ck = torch.load(path, map_location="cpu", weights_only=False)
    m = Major(ModelConfig.from_dict(ck["config"]))
    m.load_state_dict(ck["model"])
    return m.to(device).eval(), ck


@torch.no_grad()
def val_losses(model, data, device, quant, seq_len=512, rows=64, batch=16):
    out = {}
    dtype = torch.bfloat16 if device.type == "cuda" else torch.float32
    if quant >= 1.0:
        model.set_kv8(True)
    for k, src in SOURCES.items():
        try:
            ts = TokenSource(data, k, "val")
        except FileNotFoundError:
            continue
        chat_src = src.kind == "chat"
        L = seq_len + 1
        n = min(rows, max(1, ts.total // L))
        tot, cnt = 0.0, 0
        for s in range(0, n, batch):
            m = min(batch, n - s)
            toks = np.zeros((m, L), np.int64)
            masks = np.ones((m, L), np.uint8)
            for i in range(m):
                toks[i], masks[i] = ts.read((s + i) * (L - 1), L)
            b = make_batch(toks, masks, use_mask=chat_src)
            bt = {kk: torch.as_tensor(v, device=device) for kk, v in b.items()}
            with torch.autocast(device.type, dtype=dtype, enabled=device.type == "cuda"):
                ls, c = model.loss(bt["tokens"], bt["targets"], bt["seg"], quant, dtype,
                                   loss_mask=bt["loss_mask"],
                                   mask=build_mask(bt["seg"], model.cfg.kv_window),
                                   reduction="sum")
            tot += float(ls)
            cnt += int(c)
        out[k + (":assistant" if chat_src else "")] = tot / max(1, cnt)
    model.set_kv8(False)
    return out


def repetition_rate(text, n=3):
    w = text.lower().split()
    grams = [tuple(w[i:i + n]) for i in range(len(w) - n + 1)]
    return 0.0 if not grams else 1.0 - len(set(grams)) / len(grams)


def generate_all(model, tok, prompts, device, quant, params=EVAL_PARAMS):
    dtype = torch.bfloat16 if device.type == "cuda" else torch.float32
    res = []
    for line in prompts:
        turns = line.split("||")
        out = chat(model, tok, turns, params, quant=quant, device=device, dtype=dtype)
        res.append([{"user": u, "reply": r, "tokens": len(ids)}
                    for u, (r, ids) in zip(turns, out)])
    return res


def summarize(gen, max_new):
    finals = [conv[-1] for conv in gen]
    allr = [t for conv in gen for t in conv]
    return {"rep3": float(np.mean([repetition_rate(t["reply"]) for t in allr])),
            "runaway": float(np.mean([t["tokens"] >= max_new for t in allr])),
            "empty": float(np.mean([not t["reply"].strip() for t in finals])),
            "mean_tokens": float(np.mean([t["tokens"] for t in allr]))}


def write_md(path, prompts, fp, q2, title):
    with open(path, "w") as f:
        f.write(f"# {title}\n\nSampling: {EVAL_PARAMS}\n\n")
        for i, (p, a, b) in enumerate(zip(prompts, fp, q2), 1):
            f.write(f"### {i}. {p.replace('||', ' / ')}\n\n")
            for label, conv in (("FP", a), ("Q2", b)):
                for t in conv:
                    reply = t["reply"].replace("\n", " ").strip()
                    f.write(f"- **{label}** ({t['user'][:40]}): {reply}\n")
            f.write("\n")


def run_all(run_dir, ckpt="best", data="", out="", seq_len=512, n_prompts=100,
            skip_fp=False):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    path = os.path.join(run_dir, f"{ckpt}.pt") if not ckpt.endswith(".pt") else ckpt
    model, ck = load_model(path, device)
    out = out or os.path.join(run_dir, f"eval_{os.path.basename(path)[:-3]}")
    os.makedirs(out, exist_ok=True)
    tok = Tokenizer()
    t0 = time.time()
    res = {"ckpt": path, "step": ck["step"], "tokens_seen": ck["tokens_seen"]}
    if data:
        vfp = val_losses(model, data, device, 0.0, seq_len)
        vq2 = val_losses(model, data, device, 1.0, seq_len)
        res["val_fp"], res["val_q2"] = vfp, vq2
        res["val_fp_mean"] = float(np.mean(list(vfp.values()))) if vfp else None
        res["val_q2_mean"] = float(np.mean(list(vq2.values()))) if vq2 else None
        json.dump({"fp": vfp, "q2": vq2}, open(os.path.join(out, "val.json"), "w"), indent=1)
    prompts = load_prompts()[:n_prompts]
    q2 = generate_all(model, tok, prompts, device, 1.0)
    fp = q2 if skip_fp else generate_all(model, tok, prompts, device, 0.0)
    with open(os.path.join(out, "replies.jsonl"), "w") as f:
        for i, (p, a, b) in enumerate(zip(prompts, fp, q2), 1):
            f.write(json.dumps({"i": i, "prompt": p, "fp": a, "q2": b}) + "\n")
    write_md(os.path.join(out, "replies.md"), prompts, fp, q2,
             f"{os.path.basename(run_dir)} {os.path.basename(path)} "
             f"({ck['tokens_seen']/1e6:.0f}M tokens)")
    res["fp"] = summarize(fp, EVAL_PARAMS.max_new)
    res["q2"] = summarize(q2, EVAL_PARAMS.max_new)
    res["eval_seconds"] = time.time() - t0
    json.dump(res, open(os.path.join(out, "summary.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--ckpt", default="best")
    ap.add_argument("--data", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--seq-len", type=int, default=512)
    ap.add_argument("--n-prompts", type=int, default=100)
    a = ap.parse_args()
    run_all(a.run, a.ckpt, a.data, a.out, a.seq_len, a.n_prompts)
