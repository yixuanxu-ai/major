"""Export a checkpoint to a `.cact` v3 blob for the ESP32 engine, and verify it.

  python -m major.export --ckpt runs/x/best.pt --out major.cact

Checks (all must pass, else exit 1):
  1. size <= the model flash partition (0xD20000 bytes on the XIAO S3 Plus)
  2. exact tier: the exported weights in PyTorch with float KV vs the
     independent NumPy reference (tools/ref_forward.py) on the same blob:
     max |diff| / max|logit| < 1e-5 (the maths is implemented identically)
  3. deployed tier: engine logits (build/host/nd_dump, int8 KV) vs PyTorch
     Q2 forward (int8 KV): max rel err < tol (default 1e-2), identical argmax,
     top-5 overlap >= 0.95. The int8 KV cache makes values on a rounding
     boundary round differently under float reordering; two independent int8
     implementations (NumPy reference vs engine) differ by ~4e-3 on a trained
     45M model, so 1e-2 bounds that noise, not model error.
  4. greedy chat replies, PyTorch Q2 vs engine, on 10 prompts (reported)
  5. engine chat turn under the board budgets (nd_chat --board)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

import numpy as np
import torch

from .cact import write_cact
from .config import ModelConfig
from .model import Major
from .tokenizer import Tokenizer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTITION = 0xD20000
PARITY_SEQS = [
    [4, 1793, 24, 8091, 8044, 8159, 5, 24, 4, 695, 601, 24],
    [416, 8044, 8066, 876, 659, 868, 4421, 8100, 1, 30, 900, 12, 8000, 77, 77, 77, 1500,
     31, 2047, 99, 5, 3000, 4000, 5000, 6000, 7000, 8191, 14, 15, 16],
]


def export(ckpt_path, out_path):
    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    cfg = ModelConfig.from_dict(ck["config"])
    m = Major(cfg)
    m.load_state_dict(ck["model"])
    info = write_cact(out_path, cfg, m.export_tensors(), Tokenizer().cact_blob())
    return m.eval(), info


def verify(m, cact, build=os.path.join(ROOT, "build", "host"), tol=1e-2, prompts=None,
           greedy_prompts=10):
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from ref_forward import Ref
    from .cact import CactFile
    rep = {"bytes": os.path.getsize(cact), "partition": PARTITION}
    rep["fits_flash"] = rep["bytes"] <= PARTITION
    # Exact tier: deployed weights, float KV, PyTorch vs NumPy reference.
    md = Major(m.cfg).eval()
    md.load_tensors(CactFile(cact).named_tensors())
    exact = 0.0
    for toks in PARITY_SEQS:
        with torch.no_grad():
            pt = md(torch.tensor([toks])).numpy()[0]
        ref = Ref(cact, int8_kv=False).forward(toks)
        exact = max(exact, float(np.abs(pt - ref).max() / np.abs(ref).max()))
    rep["exact_fpkv_rel_err"] = exact
    # Deployed tier: int8 KV, PyTorch Q2 vs the engine.
    worst, agree, top5 = 0.0, True, []
    for toks in PARITY_SEQS:
        with torch.no_grad():
            pt = m(torch.tensor([toks]), quant=1.0).numpy()[0]
        r = subprocess.run([os.path.join(build, "nd_dump"), cact, "logits", *map(str, toks)],
                           capture_output=True, text=True, check=True)
        eng = np.array(r.stdout.split(), np.float32).reshape(len(toks), -1)
        worst = max(worst, float(np.abs(pt - eng).max() / np.abs(eng).max()))
        agree &= bool((pt.argmax(-1) == eng.argmax(-1)).all())
        a, b = np.argsort(-pt, -1)[:, :5], np.argsort(-eng, -1)[:, :5]
        top5 += [len(set(x) & set(y)) / 5 for x, y in zip(a, b)]
    rep["logit_max_rel_err"] = worst
    rep["argmax_agree"] = agree
    rep["top5_overlap"] = float(np.mean(top5))
    rep["parity_ok"] = (exact < 1e-5 and worst < tol and agree and rep["top5_overlap"] >= 0.95)
    # Output-level agreement: greedy replies, PyTorch Q2 vs engine.
    if greedy_prompts:
        from .evals import load_prompts
        from .sample import SampleParams, chat
        from .tokenizer import Tokenizer
        ps = load_prompts()[:greedy_prompts]
        gp = SampleParams(temperature=0.0, rep_penalty=1.15, max_new=48)
        tmpp = cact + ".greedy.txt"
        open(tmpp, "w").write("\n".join(ps) + "\n")
        r = subprocess.run([os.path.join(build, "nd_chat"), cact, "--prompts", tmpp, "--temp", "0",
                            "--rep", "1.15", "--max-new", "48"], capture_output=True, text=True)
        os.remove(tmpp)
        eng_replies = [json.loads(l)["turns"] for l in r.stdout.splitlines() if l.strip()]
        tok = Tokenizer()
        same, prefix = 0, []
        for p, et in zip(ps, eng_replies):
            pt = chat(m, tok, p.split("||"), gp, quant=1.0)
            for (txt, ids), e in zip(pt, et):
                same += txt == e["reply"]
                # Compare re-encodings of both texts (generated ids lack the
                # dummy-prefix space a fresh encode adds).
                ids = tok.encode(txt) if txt else []
                eids = tok.encode(e["reply"]) if e["reply"] else []
                n = 0
                while n < min(len(ids), len(eids)) and ids[n] == eids[n]:
                    n += 1
                prefix.append(n / max(1, max(len(ids), len(eids))))
        rep["greedy_identical_replies"] = f"{same}/{len(prefix)}"
        rep["greedy_mean_common_prefix"] = float(np.mean(prefix))
    pf = prompts or os.path.join(ROOT, "evals", "prompts_100.txt")
    tmp = cact + ".smoke.txt"
    with open(tmp, "w") as f:
        f.write("Hello, how are you today?\nWhat is the capital of France?||And of Italy?\n")
    r = subprocess.run([os.path.join(build, "nd_chat"), cact, "--board", "--prompts", tmp,
                        "--max-new", "32"], capture_output=True, text=True)
    os.remove(tmp)
    rep["board_run_rc"] = r.returncode
    rep["board_memory"] = r.stderr.strip().splitlines()[-1] if r.stderr.strip() else ""
    rep["smoke_replies"] = [json.loads(l)["turns"] for l in r.stdout.splitlines() if l.strip()]
    rep["ok"] = rep["fits_flash"] and rep["parity_ok"] and r.returncode == 0
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tol", type=float, default=1e-2)
    ap.add_argument("--no-verify", action="store_true")
    a = ap.parse_args(argv)
    m, info = export(a.ckpt, a.out)
    print(json.dumps(info))
    if a.no_verify:
        return 0
    rep = verify(m, a.out, tol=a.tol)
    print(json.dumps(rep, indent=1))
    with open(a.out + ".verify.json", "w") as f:
        json.dump(rep, f, indent=1)
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
