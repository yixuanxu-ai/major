#!/usr/bin/env python3
"""Sums in the middle of a chat (lines 1-12) and ordinary messages after a sum (13-24), "who is X?" (25-27) and "u good?" (28-32). Nobody doubts an answer here, so "I get something else" and the like are always wrong.  python tools/score_e25b.py replies.jsonl [-v]"""
import json, re, sys
WANT = [(100, 0), (0, "Timmy"), (42, 0), (63, 0), (55, 0), (72, 0), (12, 0), (9, "Winston"), (12, "Beatrix"), (13, "Hugo"), (18, "Delphine"), (17, "Rashid")]
LEAK = re.compile(r"get something else|worked it out again|checked again|got the same|get the same|i don't think so|i'm sure\.", re.I)
R = [json.loads(l)["turns"] for l in open(sys.argv[1])]; assert len(R) == 32
ans = lambda t: (re.match(r"^\s*Thinking:.*?Answer:\s*(.*)$", t, re.S) or [None, t])[1].strip()
num = name = calm = leak = odd = 0
for i, t in enumerate(R):
    r, a = t[-1]["reply"], ans(t[-1]["reply"]); l = bool(LEAK.search(a)); leak += l; bad = l
    if i < 12:
        v, n = WANT[i]; x = re.findall(r"\d+(?:\.\d+)?", a); g = bool(x and float(x[-1]) == v) or (v == 0 and bool(re.search(r"\b(no|none|zero)\b", a, re.I))); num += g; bad |= not g
        if n: k = n.lower() in a.lower() or not re.search(r"\b(?!There|The|You|Yes|She|He|They|That|It|No|I)[A-Z][a-z]+ (has|had|have|gets|got|is)\b", a); name += k; bad |= not k
    elif i >= 24:
        g = not l and not re.search(r"you (said|told me) ", a, re.I) and bool(re.search(["timmy", "winston", "hugo"][i - 24] + r"|your (problem|question|story|sum)|you mentioned" if i < 27 else r"\b(i'm (good|fine|okay|ok|all good|doing|here|alright)|all good|sorry|mixed up|lost|confus|made no sense|doing (well|fine|good))", a, re.I)); odd += g; bad |= not g
    else: g = not l and not re.search(r"\d+ ?[-+x/] ?\d+ ?=", r) and not re.search(r"\b(plus|minus|times|divided by)\b", a); calm += g; bad |= not g
    if bad and "-v" in sys.argv: print("   ", " / ".join(x["user"] for x in t)[-75:], "->", r.replace("\n", " / ")[:130])
print(f"  mid-chat sums {num}/12   keeps the person's name {name}/6   ordinary reply after a sum {calm}/12   who is X, u good {odd}/8   doubt phrase leaks {leak}/32")
