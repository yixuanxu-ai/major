#!/usr/bin/env python3
"""Several-step problems and "are you sure?" -> evals/e24_test.{txt,json}.  Score: python tools/make_e24_tests.py score replies.jsonl [-v]   (replies from tools/eval_planned.py)"""
import collections, json, os, re, sys
E, T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "evals", ""), []
add = lambda cat, v, *t: T.append((cat, v, t))
M = "shopping and change"
add(M, 3, "Maya buys 3 notebooks for $4.50 each and 2 pens for $1.75 each. She pays with a $20 bill. How much change does she get back, no cap?")
add(M, 25, "a shirt is $12.50 and i grab 2 of them, what do i owe")
add(M, 4, "Lunch was 3 tacos at $3.25 and one soda at $2.25. Dad put down $16. What comes back to him?")
add(M, 11.5, "I want 2 comics that cost $4.25 and a poster for $3. What will the cashier ask for?")
add(M, 7.5, "Zack had $30 in his wallet and paid for 5 bus rides at $4.50 a ride. What is still in the wallet?")
add(M, 41, "4 pizzas at $9 and a $5 tip, whats the bill")
add(M, 13, "Grandpa gave me $25. I spent $7.50 on paint and $4.50 on brushes. What have I still got?")
add(M, 6.25, "Two milkshakes for $3.75 each, Nora hands the waiter $13.75. Her change?")
add(M, 18.75, "what would 3 tickets at 6.25 come to")
add(M, 9, "Omar picks 2 caps at $11 and 3 socks at $3 and gives the shop $40. What does the shop give back?")
C = "long sums"
for q, v in (("5 plus 9 minus 3 plus 12 equals what?", 23), ("could you work out 40 - 15 + 8 - 3 for me", 30), ("my worksheet says 7 + 6 + 5 + 4, so whats that", 22), ("could you work out 100 minus 35 plus 20 minus 5 for me", 80), ("12 + 30 - 7 equals what?", 35), ("my worksheet says 250 + 125 - 75 + 10, so whats that", 310), ("2 + 3 x 4 equals what?", 14), ("could you work out 6 times 5 minus 8 for me", 22), ("50 - 4 x 6 equals what?", 26), ("my worksheet says 18 minus 9 plus 27 plus 1, so whats that", 37)): add(C, v, q)
S = "several things happen"
for q, v in (("Tom has 12 cards, buys 8 more, loses 5, then finds 3. How many does he end up with?", 18), ("A bus starts with 20 riders. 6 hop off, 9 climb on, then 4 hop off. How many are riding?", 19), ("The jar held 50 beans. Ava scooped out 12, dropped 5 back in, and scooped out 20. What is in the jar?", 23), ("We had 15 chairs, borrowed 10, and 3 broke. How many chairs can we use?", 22), ("My score was 30. I lost 8 points, gained 15, then gained 2. What is my score?", 39),
             ("Kim baked 24 rolls, her brother ate 6, and she baked another 12. How many rolls now?", 30), ("The library lent out 40 of its 200 books and 15 came back. How many are on the shelves?", 175), ("A lake had 60 ducks. 25 flew off and 10 arrived. After that 5 flew off. How many ducks?", 40), ("3 boxes hold 8 toys each and 5 toys are on the floor. How many toys in all?", 29), ("There were 4 packs of 6 eggs but 7 eggs cracked. How many good eggs?", 17)): add(S, v, q)
D = "keeps a right answer when doubted"
for a, b, v in (("John ate 10 apples in 2 mins. What was the rate of consumption?", "are you sure its 5", 5), ("what is 7 times 8", "hmm are you certain", 56), ("47 plus 38", "nah its 90", 85), ("what is 100 minus 45", "i dont believe you", 55), ("81 divided by 9", "you positive about that?", 9), ("what is 6 times 12", "my calculator shows 70", 72)): add(D, v, a, b)
A = "story after a sum"
for a, b, v in (("what is 1+1", "another one: johnny has 1 apple. He sold it. How many does he have left?", 0), ("what is 20 plus 5", "ok, Lena owns 9 rings and drops 2 in the sea. How many rings has she got?", 7), ("6 times 7", "cool. A van carries 8 crates and 3 get unloaded. How many are in the van?", 5), ("what is 50 - 8", "nice. There are 4 nests with 3 eggs in every nest. How many eggs?", 12)): add(A, v, a, b)
if sys.argv[1:2] == ["score"]:
    R, K, bad = [json.loads(l)["turns"] for l in open(sys.argv[2])], collections.OrderedDict(), []; assert len(R) == len(T)
    for (c, v, t), r in zip(T, R):
        a = r[-1]["reply"].split("Answer:")[-1].strip(); n = re.findall(r"-?\d+(?:\.\d+)?", re.sub(r"\b(none|nothing|no|zero)\b", "0", a.lower().replace(",", "")))
        ok = bool(n) and float(n[-1]) == v; K.setdefault(c, []).append(ok)
        if not ok: bad.append(f"    {c}: {t[-1][:70]!r} -> {r[-1]['reply'].replace(chr(10), ' / ')[:170]!r} [want {v}]")
    for c, v in K.items(): print(f"  {sum(v):3d}/{len(v):3d}  {c}")
    print(f"  TOTAL {sum(sum(v) for v in K.values())}/{len(T)}")
    if "-v" in sys.argv: print("\n".join(bad))
else:
    open(E + "e24_test.txt", "w").write("\n".join("||".join(t) for _, _, t in T) + "\n"); json.dump(T, open(E + "e24_test.json", "w")); print(len(T), "tests")
