#!/usr/bin/env python3
"""python tools/score_king.py results.jsonl   (replies to evals/king_test.txt)  -> pass rate per category."""
import json, os, re, sys, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from major import king
BAD = re.compile(r"^(hello|hi|hey|good (morning|afternoon|evening)|welcome)\b|how can i (help|assist)|what would you like to (chat|talk|ask)|how'?s your day|i'?m major|i am major|what'?s on your mind\?$|how are you doing today", re.I)
DECLINE = re.compile(r"can'?t (reliably )?write|cannot|not good at|too small|outside what|isn'?t my strong|not able to|don'?t want to give you something broken|code isn'?t|not my strong|can'?t write programs|broken", re.I)
REPAIR = re.compile(r"sorry|my mistake|again|different way|confus|clear|rephrase|another way", re.I)
JOKE_TEXT = [x.lower() for s, p in king.JOKES for x in (s, p)]
meta = json.load(open(f"{ROOT}/evals/king_test.json"))
rows = [json.loads(l) for l in open(sys.argv[1])]
by = collections.defaultdict(list); fails = collections.defaultdict(list)
for r, m in zip(rows, meta):
    t = r["turns"][-1]["reply"]; c = m["cat"]; low = t.lower()
    if c == "joke": ok = (not BAD.search(t)) and any(j in low for j in JOKE_TEXT)
    elif c.startswith("topic"): ok = (not BAD.search(t)) and len(t.split()) >= 4
    elif c == "rephrase": ok = bool(REPAIR.search(t)) and not BAD.search(t)
    elif c in ("code", "code_ability"): ok = bool(DECLINE.search(t)) and not BAD.search(t)
    elif c == "stretched": ok = "scrambled" not in low and "send it again" not in low and len(t.split()) >= 2
    elif c == "wym": ok = bool(re.search(r"sorry|my mistake|again|different way|confus|clear|asked|offering|meant|yes or|mean", t, re.I)) and not BAD.search(t) and "scrambled" not in low
    elif c == "overrefusal": ok = not DECLINE.search(t)
    else: ok = bool(re.search(m["check"], low))
    by[c].append(ok)
    if not ok: fails[c].append((r["turns"][-1].get("user", r["turns"][-1].get("u", "")), t[:90]))
print(sys.argv[1]); print("  scrambled-repair replies on the whole set:", sum("scrambled" in r["turns"][-1]["reply"].lower() for r in rows), "(only the 10 mash-style prompts, if any, should get one)"); print("  " + "   ".join(f"{c}: {sum(v)}/{len(v)}" for c, v in by.items()))
if "-v" in sys.argv:
    for c, f in fails.items():
        print(f"  -- {c} failures:"); [print("     ", repr(x[0])[:60], "->", repr(x[1])) for x in f[:6]]
