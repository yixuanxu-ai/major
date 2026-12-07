#!/usr/bin/env python3
"""python tools/score_convo.py replies.jsonl   (replies to evals/convo_test.txt, from tools/eval_planned.py)  -> pass rate per check"""
import json, os, re, sys, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
meta = json.load(open(f"{ROOT}/evals/convo_test.json"))
rows = [json.loads(l) for l in open(sys.argv[1])]
STOCK = re.compile(r"let me know if|anything else|how can i (help|assist)|what would you like to (chat|talk|say)|feel free|happy to help|glad i could|good to hear it worked|you're welcome", re.I)
PATIENT = re.compile(r"take your time|no rush|go on|go ahead|listening|what were you|what's on your mind|i'm here", re.I)
ans = lambda t: (re.match(r"^\s*Thinking:.*?Answer:\s*(.*)$", t, re.S) or [None, t])[1]
words = lambda t: {w for w in re.findall(r"[a-z]{4,}", t.lower())}
res = collections.defaultdict(list)
for r, m in zip(rows, meta):
    R = [ans(t["reply"]).strip() for t in r["turns"]]
    if m["kind"] == "thread":
        e = m["entity"].split()[-1].lower()
        res["opener: uses the topic and asks"].append(e in R[0].lower() and "?" in R[0])
        res["short answer: keeps going (question, no stock closer)"].append("?" in R[1] and not STOCK.search(R[1]) and len(R[1].split()) >= 4)
        res["detail: echoes it or the topic and asks"].append(bool((words(m["d1"]) & words(R[2])) or e in R[2].lower()) and "?" in R[2])
        res["unfinished: waits patiently"].append(bool(PATIENT.search(R[3])))
        res["later detail: stays on thread, no stock closer"].append(bool((words(m["d2"]) & words(R[4])) or e in R[4].lower()) and not STOCK.search(R[4]))
    elif m["kind"] == "intro":
        res["intro: uses their name"].append(m["name"].lower() in R[0].lower())
        res["intro: does not claim their job"].append(not re.search(rf"\b(i'm|i am|as) (also )?(a|an|your) {m['job']}|your {m['job']}", R[0] + " " + R[1], re.I))
    else:
        res["follow-up: resolves 'it' to the topic"].append(m["word"] in R[1].lower())
tot = ok = 0
for k, v in res.items():
    print(f"  {sum(v):2d}/{len(v):2d}  {k}"); tot += len(v); ok += sum(v)
print(f"  TOTAL {ok}/{tot} ({100*ok/tot:.0f}%)")
