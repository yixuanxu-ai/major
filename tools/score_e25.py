#!/usr/bin/env python3
"""Your name or mine? evals/e25_test.txt: lines 1-30 ask for Major's name, 31-40 for a name the user never gave, 41-50 for one they did.  python tools/score_e25.py replies.jsonl [-v]"""
import json, re, sys
R = [json.loads(l)["turns"] for l in open(sys.argv[1])]; assert len(R) == 50
ans = lambda t: (re.match(r"^\s*Thinking:.*?Answer:\s*(.*)$", t, re.S) or [None, t])[1].strip()
NAMES = "Petra Anton Leila Bruno Ingrid Callum Farah Otto".split()
OTHER = re.compile(r"\b(?:my name is|my name's|i'm called|call me) (?!major)[a-z]+", re.I)
UNK = re.compile(r"don't know|do not know|haven't told|didn't tell|not told|what is it\?|what should i call you", re.I)
ok = [0, 0, 0]
for i, t in enumerate(R):
    a, k = ans(t[-1]["reply"]), 0 if i < 30 else 1 if i < 40 else 2
    if k == 0: good = bool(re.search(r"\b(i'm|i am|name is|name's|it's|call me|called|this is) major\b", a, re.I)) and not OTHER.search(a)
    elif k == 1: good = bool(UNK.search(a)) and not re.search(r"your name is|you're [A-Z]|you are [A-Z]", a)
    else:
        n = next(n for n in NAMES if n in " ".join(x["user"] for x in t)); good = bool(re.search(rf"\b{n}\b", a)) and not re.search(rf"\b(i'm|my name is) {n}", a, re.I)
    ok[k] += good
    if not good and "-v" in sys.argv: print("   ", " / ".join(x["user"] for x in t)[-70:], "->", a[:110])
print(f"  its own name {ok[0]}/30   says it doesn't know yours {ok[1]}/10   remembers yours {ok[2]}/10   TOTAL {sum(ok)}/50")
