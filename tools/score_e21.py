#!/usr/bin/env python3
"""python tools/score_e21.py replies.jsonl [-v]   (replies to evals/e21_test.txt from tools/eval_planned.py)"""
import collections, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_e20 import ROOT, ans, fact_ok
S, bad = collections.OrderedDict(), collections.defaultdict(list)
meta, rows = json.load(open(f"{ROOT}/evals/e21_test.json")), [json.loads(l) for l in open(sys.argv[1])]
assert len(meta) == len(rows)
NUM = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())} | {"none": "0", "nothing": "0", "no": "0"}
wrong = 0
for m, row in zip(meta, rows):
    t = row["turns"][-1]; r = ans(t["reply"]); c = m["cat"]; calc = bool(re.search("calculator", t["reply"]))
    if "v" in m:
        n = re.findall(r"-?\d+(?:\.\d+)?", " ".join(NUM.get(w.lower().strip(".,!"), w) for w in r.replace(",", "").rstrip(".").split())); ok = bool(n) and float(n[-1]) == m["v"]; wrong += not ok and not calc
    elif c == "too big: says so": ok = calc
    elif c == "fact follow-up": ok = fact_ok(m, r)
    else: ok = not re.search(r"capital|continent|\bwrote\b|\d", r) and len(r.split()) >= 3
    S.setdefault(c, []).append(ok)
    if not ok: bad[c].append(f"{' > '.join(x['user'] for x in row['turns'])[-95:]!r} -> {t['reply'][-110:]!r}  [want {m.get('v', m.get('key', ''))}]")
for k, v in S.items(): print(f"  {sum(v):3d}/{len(v):3d} {100 * sum(v) / len(v):4.0f}%  {k}")
M = [x for k, v in S.items() if "fact" not in k and "quiz" not in k for x in v]; print(f"  MATHS {sum(M)}/{len(M)} ({100 * sum(M) / len(M):.0f}%), confidently wrong {wrong}")
if "-v" in sys.argv:
    for k, v in bad.items(): print("--", k); [print("    ", x) for x in v[:5]]
