#!/usr/bin/env python3
"""Parity: released Needle 2 weights in the PyTorch model vs the NumPy
reference (tools/ref_forward.py) and the C engine (nd_dump logits).

  python tools/parity_needle2.py assets/needle2/needle2.cact build/host/nd_dump
"""
import argparse
import os
import subprocess
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from major.cact import CactFile  # noqa: E402
from major.model import Major  # noqa: E402

PROMPTS = [
    [2, 100, 200, 300],
    [2, 4, 1209, 30, 5, 47, 900, 12, 8000, 3, 77, 77, 77, 1500, 6, 7, 31, 2047],
]


def engine_logits(binary, blob, toks, vocab):
    r = subprocess.run([binary, blob, "logits", *map(str, toks)],
                       capture_output=True, text=True, check=True)
    return np.array(r.stdout.split(), np.float32).reshape(len(toks), vocab)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("blob")
    ap.add_argument("engine")
    ap.add_argument("--tol", type=float, default=2e-3,
                    help="max |dlogit| / max|logit| allowed")
    args = ap.parse_args()

    cf = CactFile(args.blob)
    cfg = cf.config()
    model = Major(cfg).eval()
    model.load_tensors(cf.named_tensors())
    print(f"loaded {model.num_params()/1e6:.2f}M params from {args.blob}")

    from ref_forward import Ref
    ok = True
    for toks in PROMPTS:
        with torch.no_grad():
            model.set_kv8(False)
            pt = model(torch.tensor([toks])).numpy()[0]
            model.set_kv8(True)
            pt8 = model(torch.tensor([toks])).numpy()[0]
        ref = Ref(args.blob, int8_kv=False).forward(toks)
        ref8 = Ref(args.blob, int8_kv=True).forward(toks)
        eng = engine_logits(args.engine, args.blob, toks, cfg.vocab_size)

        def cmp(a, b):
            rel = np.abs(a - b).max() / np.abs(b).max()
            agree = (a.argmax(-1) == b.argmax(-1)).mean()
            return rel, agree
        for label, a, b in (("torch fp-kv  vs numpy fp-kv ", pt, ref),
                            ("torch int8kv vs numpy int8kv", pt8, ref8),
                            ("torch int8kv vs C engine    ", pt8, eng),
                            ("numpy int8kv vs C engine    ", ref8, eng)):
            rel, agree = cmp(a, b)
            flag = "OK" if rel < args.tol and agree == 1.0 else "FAIL"
            ok &= flag == "OK"
            print(f"T={len(toks):3d}  {label}  max rel err {rel:.2e}  argmax agree {agree:.0%}  {flag}")
    print("PARITY PASS" if ok else "PARITY FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
