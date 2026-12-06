#!/usr/bin/env python3
"""Verify the eval prompts never occur in the chat training data.

Scans every conversation in the given token shards and flags an eval turn if
any training user turn matches it exactly (normalised) or shares >= 60% of
its word 4-grams (word 2-grams for prompts shorter than 4 words) while being
at most 2x + 3 words long (i.e. essentially the same question).

  python tools/check_eval_contamination.py evals/prompts_100.txt runs/chat_shards/*.bin
"""
import re
import sys

import numpy as np

sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__file__), ".."))
from major.tokenizer import EOS_ID, Tokenizer  # noqa: E402


def norm(s):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s.lower()).split())


def grams(s, n):
    w = norm(s).split()
    return {tuple(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def main():
    prompts_path, shards = sys.argv[1], sys.argv[2:]
    tok = Tokenizer()
    ev = [l.strip() for l in open(prompts_path) if l.strip() and not l.startswith("#")]
    turns = [(i, t) for i, p in enumerate(ev, 1) for t in p.split("||")]
    exact = {norm(t): i for i, t in turns}
    idx = {}
    for i, t in turns:
        n = 4 if len(norm(t).split()) >= 4 else 2
        for g in grams(t, n):
            idx.setdefault((n, g), set()).add(i)
    best = {}
    hits_exact = set()
    nconv = 0
    for f in shards:
        a = np.fromfile(f, np.uint16)
        st = 0
        for e in np.nonzero(a == EOS_ID)[0]:
            text = tok.decode(a[st:e].tolist())
            st = e + 1
            nconv += 1
            for m in re.finditer(r"<\|im_start\|>user\n(.*?)<\|im_end\|>", text, re.S):
                u = m.group(1)
                if norm(u) in exact:
                    hits_exact.add(exact[norm(u)])
                for n in (4, 2):
                    ug = grams(u, n)
                    cand = set()
                    for g in ug:
                        cand |= idx.get((n, g), set())
                    for i in cand:
                        for j, t in turns:
                            if j != i:
                                continue
                            tg = grams(t, n)
                            # Only a short training turn (about the same
                            # question) counts; a shared phrase inside a long,
                            # different request is not contamination.
                            if len(norm(u).split()) > 2 * len(norm(t).split()) + 3:
                                continue
                            if tg and (4 if len(norm(t).split()) >= 4 else 2) == n:
                                ov = len(tg & ug) / len(tg)
                                if ov > best.get(i, (0, ""))[0]:
                                    best[i] = (ov, u[:80])
    near = {i: v for i, v in best.items() if v[0] >= 0.6}
    print(f"scanned {nconv} conversations")
    print(f"exact matches: {sorted(hits_exact)}")
    print(f"near matches (>=60% n-gram overlap): {len(near)}")
    for i, (ov, u) in sorted(near.items()):
        print(f"  #{i} {ev[i-1]!r} ~ {ov:.0%} {u!r}")
    return 1 if hits_exact or near else 0


if __name__ == "__main__":
    sys.exit(main())
