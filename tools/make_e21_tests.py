#!/usr/bin/env python3
"""E21 tests: python tools/make_e21_tests.py -> evals/e21_test.{txt,json}, evals/e21_pairs.json (sums never trained)"""
import json, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from major import e20, e21
E, rng, T, P = f"{e20.ROOT}/evals/", random.Random(21), [], []
add = lambda cat, turns, **m: T.append((turns, {"cat": cat, **m}))
wrap = lambda e: rng.choice(e21.HELD_WRAP).format(e=e)
while len(P) < 30:
    a, b = rng.randint(13, 98), rng.randint(13, 98)
    if a % 10 and b % 10 and ("+", a, b) not in P: P.append(("+", a, b)); add("two-digit +", [wrap(f"{a} plus {b}" if len(P) % 2 else f"{a} + {b}")], v=a + b)
while len(P) < 60:
    a, b = rng.randint(30, 98), rng.randint(12, 89)
    if a - b > 3 and b % 10 and ("-", a, b) not in P: P.append(("-", a, b)); add("two-digit -", [wrap(f"{a} minus {b}" if len(P) % 2 else f"{a} - {b}")], v=a - b)
for k in range(24):
    a, b = rng.randint(2, 12), rng.randint(2, 12); add("times, in words", [wrap(f"{e21.word(a)} times {e21.word(b)}" if k % 2 else f"{a} times {b}")], v=a * b)
for k in range(16):
    a, b = rng.randint(3, 20), rng.randint(2, 18); a, b = max(a, b), min(a, b); add("plus and minus, in words", [wrap(f"{e21.word(a)} {'plus' if k % 2 else 'minus'} {e21.word(b)}")], v=a + b if k % 2 else a - b)
for k in range(12):
    b, q = rng.randint(2, 10), rng.randint(2, 10); add("divided by", [wrap(f"{b * q} divided by {b}")], v=q)
for k in range(30):
    q, _, v = e21.story(rng, held=e21.HELD_STORY[k % len(e21.HELD_STORY)]); add("story, new situation", [q], v=v)
add("story, new situation", ["johnny has 1 apple. He sold it. How many does he have left?"], v=0); add("story, new situation", ["what is 1+1", "another one: johnny has 1 apple. He sold it. How many does he have left?"], v=0)
for a, b, c, d in ((6, 7, 8, 4), (9, 3, 5, 6), (4, 4, 7, 7), (8, 2, 3, 9)): add("sum follow-up", [f"whats {a} times {b}", f"alright, then {c} times {d}"], v=c * d)
for a, b, c in ((5, 3, 4), (9, 6, 2), (7, 7, 5)): add("sum follow-up", [f"what is {a} + {b}", f"great, throw in {c} more"], v=a + b + c)
for e, n in (("4312 times 87", 375144), ("763 plus 918", 1681), ("5000 divided by 13", 384.62), ("812 minus 377", 435)): add(*(("bigger sums", [f"what is {e}"]) if n else ("too big: says so", [f"what is {e}"])), **({"v": n} if n else {}))      # E23: there is a calculator, so these are expected to be worked out
Q = {"cap": ("what is the capital of france", "The capital of"), "def": ("what is a cat", ""), "who": ("who was marie curie", ""), "cont": ("what continent is italy in", "")}
G = e21.groups()
for k, g in G.items():
    for x, q, a, ask in g:
        if x.lower() in e21.HELD_X:
            f = rng.choice([y for y in g if y[0] != x]); key = next(z["key"] for z in e20.facts() if z["a"] == a)
            for s in rng.sample(["what about {x}?", "and {x}?", "how about {x}"], 2 if k == "cap" else 1): add("fact follow-up", [f[1][0], s.format(x=x.lower())], kind={"cap": "cap", "def": "def", "who": "who"}.get(k, "qa"), key=key)
add("fact follow-up", ["What is the capital of china?", "What about germany?"], kind="cap", key="Berlin")
for u, x in (("i like running", "cycling"), ("i had sushi today", "ramen"), ("im thinking of getting a pet", "a hamster"), ("i watched a comedy last night", "a thriller"), ("my weekend was nice", "yours"), ("i play the guitar", "singing")): add("not a quiz", [u, f"what about {x}?"])
open(E + "e21_test.txt", "w").write("\n".join("||".join(t) for t, _ in T) + "\n"); json.dump([m for _, m in T], open(E + "e21_test.json", "w")); json.dump(P, open(E + "e21_pairs.json", "w")); print(len(T), "tests")
