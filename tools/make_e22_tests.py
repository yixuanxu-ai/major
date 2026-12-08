#!/usr/bin/env python3
"""E22 tests: full-sentence maths, rates, "can you do math", taking back odd words -> evals/e22_test.{txt,json}.  Score: python tools/make_e22_tests.py score replies.jsonl [-v]"""
import asyncio, collections, json, os, random, re, sys
E = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "evals", "")
T = []
add = lambda cat, want, *turns: T.append((turns, cat, want))
J = "Johnny had 16 apples. He ate 15 in 2 seconds. What is the remaining apples"
add("rate and time", r"\b(1|one) apple\b", J)
add("rate and time", r"7 and a half|7\.5", J, "What was his rate of consumption in seconds")
for a, t, v, w in ((12, 3, 4, "Johnny gobbled {a} grapes in {t} seconds. What's the grapes-per-second figure?"), (20, 5, 4, "A baker finishes {a} loaves in {t} hours. What is the hourly number of loaves?"), (18, 6, 3, "It took {t} minutes to wash {a} cups. How many cups got washed each minute?"), (30, 10, 3, "A printer does {a} pages in {t} minutes. Pages per minute?"),
                   (14, 2, 7, "Johnny read {a} pages over {t} days. What's the daily number?"), (40, 8, 5, "A bus goes {a} km in {t} hours. How many km each hour on average?"), (16, 4, 4, "Grandma knitted {a} squares in {t} days. How many squares a day?"), (9, 3, 3, "A frog jumps {a} times in {t} seconds. How many jumps a second?")):
    add("rate and time", rf"\b{v}\b(?!.*\d)", w.format(a=a, t=t))
for q in ("are you any good with numbers?", "would you be able to work out a sum for me?", "i have a maths question, can you handle that?", "is arithmetic something you're ok at?", "you any good at times tables?", "can you do subtraction?"):
    add("says it can do maths", r"^(?!.*\b(code|program)).*\b(yes|sure|i can|yep|of course|sums?|small numbers)\b", q); add("says it can do maths", r"^(?!.*\b(code|program)).*\b(yes|sure|i can|yep|of course|sums?|small numbers)\b", "hello", q)
for q in ("can you build me a website in html?", "could you debug this c++ program?", "would you write a script for me?"): add("still honest about code", r"not |n't|isn't", q)
OWN = r"sorry|oops|mistake|ignore|mixed up|no sense|came out|not a real|isn't a real|i meant"
for u, a, q in (("I liek chicken rice", "Chicken rice is a classic. Do you like it spicy orange?", "What spicy orange?"), ("i sketch a lot", "Sketching is fun. Do you sketch with a window soup?", "what window soup?"), ("long day at work", "Maybe try a warm bath and a paper lamp nap.", "whats a paper lamp nap"),
                ("i have a dog", "Dogs are great. Does he like the purple stairs?", "huh, which purple stairs"), ("i went hiking", "Nice! Did you see the cloud fork?", "cloud fork?"), ("i ate sushi", "Sushi is great. Do you dip it in shoe weather?", "shoe weather??"), ("i ride a bike", "Cycling is fun. Is your bike a jelly Tuesday?", "wdym jelly tuesday"), ("i like tea", "Tea is lovely. Do you take it with gravel music?", "with what?")):
    add("takes back odd words", OWN, u, "=" + a, q)
for x, w in (("a volcano", "lava|rock|erupt|mountain"), ("a robot", "machine"), ("a desert", "dry|sand"), ("gravity", "pull|force")): add("explains a real thing it mentioned", w, "any topic ideas", f"=We could chat about {x}.", f"ok what's {x} exactly")
rng, P = random.Random(22), []
W = ["could you work out {e} for me", "my worksheet says {e}, so whats that", "{e} equals what?"]
for k in range(42):
    op = "+-x"[k % 3]; a, b = rng.randint(101, 989), rng.randint(101, 989) if op != "x" else rng.randint(3, 9)
    a, b = max(a, b), min(a, b); v = a + b if op == "+" else a - b if op == "-" else a * b; P.append((op, a, b))
    add({"+": "three-digit plus", "-": "three-digit minus", "x": "three-digit times one digit"}[op], rf"(?<!\d){v}\D*$", rng.choice(W).format(e=f"{a} {dict(zip('+-x', ('plus', 'minus', 'times')))[op]} {b}" if k % 2 else f"{a} {op} {b}"))
for e, v in (("48213 plus 9377", "57590"), ("627 times 384", "240768"), ("7744 divided by 31", r"249\.81"), ("20500 minus 6188", "14312")): add("bigger sums", rf"(?<!\d){v}\D*$", f"{e} equals what?")      # E23: was "says it is too big"
# E23: situations that are in no training example
for q, v in (("A farmer had 45 sheep. A wolf scared away 17. How many sheep stayed?", 28), ("My phone was at 80 percent and dropped by 35. What percent is it at?", 45), ("The plane had 150 seats and 112 were taken. How many seats were empty?", 38), ("It was 21 degrees and got 8 degrees colder. How cold is it?", 13), ("I baked 60 muffins and my family finished 42. How many can I freeze?", 18),
             ("My garden has 14 tulips and 23 roses. How many flowers is that?", 37), ("The trip took 3 hours by train and 2 hours by car. How long was the whole trip?", 5), ("A tree was 120 cm tall and grew 35 cm. How tall is it?", 155), ("I saved 250 dollars and my aunt gave me 75. How much do I have?", 325), ("The choir had 18 singers and 7 joined. How big is the choir?", 25),
             ("A spider has 8 legs. How many legs do 6 spiders have?", 48), ("A movie ticket is 12 dollars. What do 5 tickets cost?", 60), ("Each egg carton holds 12 eggs. How many eggs fit in 9 cartons?", 108), ("A car needs 4 wheels. How many wheels do 15 cars need?", 60),
             ("A ribbon of 56 cm is cut into 7 equal pieces. How long is each piece?", 8), ("72 students ride in 3 buses, the same number in each. How many on one bus?", 24), ("A 96 page book takes me 8 evenings. How many pages an evening?", 12), ("5 kids want to share 35 crackers fairly. What does each kid get?", 7)):
    add("story, situation never trained", rf"(?<![\d.]){v}(?![\d.]*\d)\D*$", q)
for q, v in (("whats 1,250 plus 3,499", 4749), ("my rent is 1,450 and it went up by 125, so what is it now", 1575), ("seven hundred and twelve minus ninety eight equals what?", 614), ("could you work out 3.5 times 4 for me", 14), ("could you work out 12.50 plus 7.25 for me", r"19\.75")): add("commas, words and decimals", rf"(?<![\d.]){v}\D*$", q)


async def run(model, out, planned):
    """Replies through the website's own engine, so the odd earlier reply can be put in the history."""
    sys.path.insert(0, E + "../web"); import server
    server.MODELS["t"] = os.path.abspath(model); server.PLANNED |= {"t"} if planned else set(); server.CALC |= set() if os.environ.get("NO_CALC") else {"t"}
    with open(out, "w") as f:
        for t, _, _ in T:
            e = server.Engine("t", 0.3, 220); await e.start(); r, i = "", 0
            while i < len(t):
                if i + 1 < len(t) and t[i + 1].startswith("="): await e.feed(t[i], t[i + 1][1:]); i += 2; continue
                r = "".join([d async for d, s in e.ask(t[i]) if d]); i += 1
            await e.stop(); f.write(json.dumps({"reply": r}) + "\n")


if sys.argv[1:2] == ["run"]: asyncio.run(run(sys.argv[2], sys.argv[3], sys.argv[4] == "think"))
elif sys.argv[1:2] == ["score"]:
    S, bad, rows = collections.OrderedDict(), [], [json.loads(l) for l in open(sys.argv[2])]; assert len(rows) == len(T)
    for (t, cat, w), r in zip(T, rows):
        a = r["reply"].split("Answer:")[-1].strip(); ok = bool(re.search(w, a, re.I | re.S)); S.setdefault(cat, []).append(ok)
        if not ok: bad.append(f"    {cat}: {t[-1][:60]!r} -> {a[:120]!r}")
    for k, v in S.items(): print(f"  {sum(v):3d}/{len(v):3d}  {k}")
    if "-v" in sys.argv: print("\n".join(bad))
else:
    open(E + "e22_test.txt", "w").write("\n".join("||".join(x for x in t if not x.startswith("=")) for t, _, _ in T) + "\n"); json.dump([list(t) for t, _, _ in T], open(E + "e22_test.json", "w")); json.dump(P, open(E + "e22_pairs.json", "w")); print(len(T), "tests")
