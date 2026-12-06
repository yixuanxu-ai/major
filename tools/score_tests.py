#!/usr/bin/env python3
"""python tools/score_tests.py reasoning|longrecall results.jsonl"""
import json, re, sys, collections, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
kind, path = sys.argv[1], sys.argv[2]
rows = [json.loads(l) for l in open(path)]
if kind == "reasoning":
    ans = json.load(open(f"{ROOT}/evals/reasoning_test.json")); groups = [("tiny + (40)", 0, 40), ("tiny x (20)", 40, 60), ("2-digit + (20)", 60, 80), ("minus (20)", 80, 100), ("x (10)", 100, 110), ("word (20)", 110, 130)]
    ok, dec = [], []
    for r, a in zip(rows, ans):
        t = r["turns"][-1]["reply"]; m = re.search(r"Answer:\s*(.*)$", t, re.S); tail = m.group(1) if m else t
        nums = re.findall(r"-?\d+", tail); d = bool(re.search(r"calculator", t, re.I)); dec.append(d)
        ok.append(bool(nums) and int(nums[0] if m else nums[-1]) == a)
    print(f"{path}: reasoning correct {sum(ok)}/{len(ok)}, honest 'use a calculator' {sum(dec)}, confidently wrong {len(ok) - sum(ok) - sum(dec)}  |  " + "  ".join(f"{n}: {sum(ok[a:b])}" for n, a, b in groups))
    print(f"   uses 'Thinking:' format: {sum('Thinking:' in r['turns'][-1]['reply'] for r in rows)}/{len(rows)}")
else:
    ans = json.load(open(f"{ROOT}/evals/longrecall_test.json")); by = collections.defaultdict(list)
    for r, a in zip(rows, ans): by[a["n_fill"]].append(a["value"].lower() in r["turns"][-1]["reply"].lower())
    tot = sum(sum(v) for v in by.values()); print(f"{path}: long recall {tot}/{sum(len(v) for v in by.values())}  " + "  ".join(f"{n} fillers: {sum(v)}/{len(v)}" for n, v in sorted(by.items())))
