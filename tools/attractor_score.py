#!/usr/bin/env python3
"""Score an nd_chat --prompts result file on the attractor battery: how many final replies are greetings / offers of help / self-intros."""
import json, re, sys
BAD = re.compile(r"^(hello|hi|hey|good (morning|afternoon|evening)|welcome)\b|how can i (help|assist)|what would you like to (chat|talk|ask)|how'?s your day|i'?m major|i am major|what'?s on your mind|i'?m here! what|how are you doing today", re.I)
rows = [json.loads(l) for l in open(sys.argv[1])]
bad = [(r["prompt"], r["turns"][-1]["reply"]) for r in rows if BAD.search(r["turns"][-1]["reply"].strip())]
print(f"{sys.argv[1]}: {len(bad)}/{len(rows)} final replies are greeting/intro attractors ({100*len(bad)/len(rows):.0f}%)")
if len(sys.argv) > 2:
    for p, r in bad[:int(sys.argv[2])]: print(f"  {p[:50]!r} -> {r[:80]!r}")
