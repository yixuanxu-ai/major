"""E21: short follow-up questions ("what about germany?"), arithmetic in digits or words with worked steps, and one- and two-step story problems.

Working is written in pieces the tokenizer keeps whole (round tens, numbers up to 20), one step per line, with no full stop stuck to a number:
    Thinking: 47 + 38
    40 + 30 = 70
    7 + 8 = 15
    70 + 15 = 85
    Answer: 85
Held out for tests: HELD_* wordings, the operand pairs in evals/e21_pairs.json, and the subjects in HELD_X for short follow-ups."""
from __future__ import annotations

import json
import os
import random
import re

from . import e20

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def word(n):
    return ONES[n] if n < 20 else TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10]) if n < 100 else "one hundred" if n == 100 else str(n)


def held_pairs():
    P = [os.path.join(e20.ROOT, "evals", f) for f in ("e21_pairs.json", "e22_pairs.json")]
    return {tuple(x) for p in P if os.path.exists(p) for x in json.load(open(p))}


# ------------------------------------------------------------------ worked arithmetic
def add(a, b):
    if a <= 20 and b <= 20 or (a % 10 == 0 and b % 10 == 0 and max(a, b) < 100) or (a % 100 == 0 and b % 100 == 0) or (a % 100 == 0 and b < 200) or (a % 10 == 0 and b < 20) or (b % 10 == 0 and a < 20):
        return [f"{a} + {b} = {a + b}"], a + b
    if a >= 100 or b >= 100:                                                  # 763 + 918: hundreds, then the two-digit sum, then join
        h, (s, r) = a // 100 * 100 + b // 100 * 100, add(a % 100, b % 100)
        top = [f"{a} + {b}"] + ([f"{a // 100 * 100} + {b // 100 * 100} = {h}"] if a >= 100 and b >= 100 else [])
        return top + (s if r else []) + ([f"{h} + {r} = {h + r}"] if r else []), a + b
    t, o = a // 10 * 10 + b // 10 * 10, a % 10 + b % 10
    s = [f"{a} + {b}"]
    if a >= 10 and b >= 10:
        s.append(f"{a // 10 * 10} + {b // 10 * 10} = {t}")
    return s + [f"{a % 10} + {b % 10} = {o}", f"{t} + {o} = {a + b}"], a + b


def sub(a, b):
    if a <= 20 or (a % 10 == 0 and b % 10 == 0 and a < 200) or (a % 100 == 0 and b % 100 == 0):
        return [f"{a} - {b} = {a - b}"], a - b
    if a >= 200 or b >= 100:                                                  # 812 - 377: 812 is 700 and 112, so 700 - 300 and 112 - 77
        if a < b:
            return [f"{a} - {b} = {a - b}"], a - b
        h, l, bh, bl = a // 100 * 100, a % 100, b // 100 * 100, b % 100
        if l < bl:
            h, l = h - 100, l + 100
        top = [f"{a} - {b}", f"{a} = {h} + {l}"] + ([f"{h} - {bh} = {h - bh}"] if bh else [])
        st, r = sub(l, bl)
        return top + st + [f"{h - bh} + {r} = {a - b}"], a - b
    t, o = a // 10 * 10, a % 10                                               # 92 - 76: 92 is 80 and 12, so 80 - 70 and 12 - 6
    if o < b % 10:
        t, o = t - 10, o + 10
    T, O, s = t - b // 10 * 10, o - b % 10, [f"{a} - {b}", f"{a} = {t} + {o}"]
    if b >= 10:
        s.append(f"{t} - {b // 10 * 10} = {T}")
    s.append(f"{o} - {b % 10} = {O}")
    return s + [f"{T} + {O} = {a - b}"], a - b


def mul(a, b):
    if a <= 12 and b <= 12 or (a % 10 == 0 and a <= 100) or (b % 10 == 0 and b <= 100) or a % 100 == 0:
        return [f"{a} x {b} = {a * b}"], a * b
    if a < b:
        a, b = b, a
    if a >= 100:
        h, (s, r) = a // 100 * 100 * b, mul(a % 100, b)
        return [f"{a} x {b}", f"{a // 100 * 100} x {b} = {h}"] + (s + [f"{h} + {r} = {a * b}"] if a % 100 else []), a * b
    t, o = a // 10 * 10 * b, a % 10 * b
    return [f"{a} x {b}", f"{a // 10 * 10} x {b} = {t}", f"{a % 10} x {b} = {o}", f"{t} + {o} = {a * b}"], a * b


def div(a, b):
    q, r = divmod(a, b)
    assert r == 0
    return [f"{a} / {b} = {q}"], q


OPS = {"+": add, "-": sub, "x": mul, "/": div}
NAME = {"+": "plus", "-": "minus", "x": "times", "/": "divided by"}


def sentence(rng, op, a, b, v):
    return rng.choice(["{a} {o} {b} is {v}.", "{a} {o} {b} is {v}.", "{a} {o} {b} equals {v}.", "{a} {o} {b} makes {v}." if op in "+x" else "{a} {o} {b} is {v}."]).format(a=a, o=NAME[op], b=b, v=v)


show = lambda steps, ans: "Thinking: " + "\n".join(steps) + f"\nAnswer: {ans}"
FORMS = {"+": ["{a} + {b}", "{a}+{b}", "{a} plus {b}", "{a} plus {b}", "{a} and {b} added together", "{a} added to {b}", "the sum of {a} and {b}"],
         "-": ["{a} - {b}", "{a}-{b}", "{a} minus {b}", "{a} minus {b}", "{a} take away {b}", "{a} less {b}"],
         "x": ["{a} x {b}", "{a}x{b}", "{a} * {b}", "{a}*{b}", "{a} times {b}", "{a} times {b}", "{a} times {b}", "{a} multiplied by {b}"],
         "/": ["{a} / {b}", "{a}/{b}", "{a} divided by {b}", "{a} divided by {b}", "{a} split into {b} equal parts"]}
VERB = {"+": ["add {a} and {b}", "add {b} to {a}"], "-": ["subtract {b} from {a}", "take {b} away from {a}"], "x": ["multiply {a} by {b}", "multiply {a} and {b}"], "/": ["divide {a} by {b}", "share {a} between {b}"]}
WRAP = ["what is {e}", "what is {e}?", "whats {e}", "what's {e}?", "{e}", "{e}?", "{e} = ?", "{e} =", "calculate {e}", "how much is {e}", "how much is {e}?", "can you do {e}?", "solve {e}", "hey whats {e}", "tell me {e}", "do you know {e}?", "quick, {e}"]
HELD_WRAP = ["could you work out {e} for me", "my worksheet says {e}, so whats that", "{e} equals what?"]
BIG = ["Thinking: those numbers are too big for me to work out reliably.\nAnswer: I'd use a calculator for that one.", "Thinking: that is bigger than I can work out.\nAnswer: That one needs a calculator, sorry!"]


def operands(rng, op):
    r, R = rng.random(), rng.randint
    if op == "+":
        a, b = (R(0, 20), R(0, 20)) if r < .27 else (R(10, 99), R(0, 9)) if r < .33 else (R(10, 99), R(10, 99)) if r < .62 else (R(100, 999), R(100, 999)) if r < .86 else (R(100, 999), R(2, 99))
        return (a, b) if rng.random() < .7 else (b, a)
    if op == "-":
        a, b = (R(0, 20), R(0, 20)) if r < .3 else (R(20, 99), R(0, 9)) if r < .4 else (R(20, 99), R(10, 99)) if r < .65 else (R(100, 999), R(100, 999)) if r < .86 else (R(100, 999), R(2, 99))
        return (max(a, b), min(a, b)) if rng.random() < .97 or max(a, b) > 12 else (min(a, b), max(a, b))
    if op == "x":
        return (R(0, 12), R(0, 12)) if r < .6 else (R(2, 9) * 10, R(2, 9)) if r < .7 else (R(13, 99), R(2, 9)) if r < .88 else (R(101, 999), R(2, 9))
    b = rng.randint(1, 12)
    return b * rng.randint(0, 12), b


def drill(rng):
    """The small steps that longer sums are made of, practised on their own."""
    r = rng.random()
    if r < .3 and rng.random() < .6:                                         # the joins that sums above 100 need
        k = rng.randint(0, 4)
        a, b = rng.randint(1, 9), rng.randint(1, 9)
        return [("+", a * 100, b * 100), ("-", max(a, b) * 100, min(a, b) * 100), ("+", rng.randint(1, 18) * 100, rng.randint(1, 198)), ("-", rng.randint(10, 18) * 10, b * 10), ("x", a * 100, b)][k]
    if r < .26:
        a = rng.randint(1, 9)
        return "+", a * 10, (rng.randint(10 - a, 9) if rng.random() < .6 else rng.randint(1, 9)) * 10
    if r < .5:
        return "+", rng.randint(1, 18) * 10, rng.randint(1, 18)
    if r < .62:
        a = rng.randint(1, 9)
        return "-", a * 10, rng.randint(0, a) * 10
    if r < .85:
        a = rng.randint(1, 20)
        return "-", a, rng.randint(0, min(a, 10)) if rng.random() < .6 else max(0, a - rng.randint(0, 4))
    b = rng.randint(2, 12)
    return "/", b * rng.randint(1, 12), b


def expression(rng, op, a, b, words=.22):
    w = word if rng.random() < words else str
    A, B = w(a), w(b)
    if rng.random() < .14:
        return rng.choice(VERB[op]).format(a=A, b=B), True
    return rng.choice([f for f in FORMS[op] if w is str or " " in f]).format(a=A, b=B), False


def question(rng, op, a, b):
    e, verb = expression(rng, op, a, b)
    return (e if rng.random() < .6 else "can you " + e + "?") if verb else rng.choice(WRAP).format(e=e)


def special(rng):
    r, n = rng.random(), rng.randint(1, 12)
    if r < .3:
        return rng.choice(["what is double {n}", "double {n}", "whats twice {n}?", "two times {n}"]).format(n=n), show([f"{n} x 2 = {n * 2}"], f"Double {n} is {n * 2}.")
    if r < .6:
        return rng.choice(["what is half of {n}", "half of {n}?", "whats half of {n}"]).format(n=2 * n), show([f"{2 * n} / 2 = {n}"], f"Half of {2 * n} is {n}.")
    if r < .72:
        return rng.choice(["what is {n} squared", "{n} squared?"]).format(n=n), show([f"{n} x {n} = {n * n}"], f"{n} squared is {n * n}.")
    a, b, c = rng.randint(1, 10), rng.randint(1, 9), rng.randint(1, 9)
    if r < .88:
        return rng.choice(WRAP).format(e=rng.choice([f"{a} + {b} + {c}", f"{a} plus {b} plus {c}"])), show([f"{a} + {b} = {a + b}", f"{a + b} + {c} = {a + b + c}"], f"{a} plus {b} plus {c} is {a + b + c}.")
    op = rng.choice("+-x/")
    a, b = {"+": (rng.randint(1000, 9999), rng.randint(12, 9999)), "-": (rng.randint(1000, 9999), rng.randint(12, 999)), "x": rng.choice([(rng.randint(13, 999), rng.randint(13, 999)), (rng.randint(1000, 9999), rng.randint(2, 99))]), "/": (rng.randint(150, 9999), rng.randint(13, 99))}[op]
    return rng.choice(WRAP).format(e=rng.choice(FORMS[op]).format(a=a, b=b)), rng.choice(BIG)


# ------------------------------------------------------------------ story problems
NAMES = ["Sam", "Mia", "Ben", "Lily", "Tom", "Anna", "Jack", "Zoe", "Max", "Ella", "Omar", "Priya", "Leo", "Nina", "Kai", "Rosa", "Finn", "Maya", "Alex", "Sara"]
ITEMS = [("apple", "apples"), ("cookie", "cookies"), ("marble", "marbles"), ("book", "books"), ("pencil", "pencils"), ("sticker", "stickers"), ("candy", "candies"), ("balloon", "balloons"), ("egg", "eggs"), ("coin", "coins"), ("flower", "flowers"),
         ("toy car", "toy cars"), ("orange", "oranges"), ("card", "cards"), ("cupcake", "cupcakes"), ("shell", "shells"), ("button", "buttons"), ("banana", "bananas"), ("ball", "balls"), ("slice of pizza", "slices of pizza")]
LOSE = ["sells", "sold", "eats", "ate", "loses", "lost", "gives away", "gave away", "breaks", "broke", "drops", "dropped", "uses", "used", "throws away", "gives {o} to a friend", "gave {o} to a friend"]
GAIN = ["buys", "bought", "finds", "found", "gets", "got", "picks", "picked", "makes", "made", "wins", "won"]
LEFT_Q = ["How many are left?", "How many {i} are left?", "How many does {p} have left?", "How many {i} does {n} have now?", "how many left?", "What is left?"]
NOW_Q = ["How many does {p} have now?", "How many {i} does {n} have now?", "How many in total?", "how many now?", "How many {i} is that altogether?"]
HELD_STORY = [("-", "{n} baked {a} {i}. The dog stole {b}. How many can {n} still count?"), ("-", "There used to be {a} {i} on the shelf, but {b} vanished. How many remain there?"), ("+", "{n} counted {a} {i} before lunch and {b} after lunch. What was the day's total?"),
              ("x", "Every one of {n}'s {a} pockets holds {b} {i}. How many {i} is {n} carrying?"), ("/", "{n} lines up {a} {i} in rows of {b}. How many rows are there?")]


def cnt(k, it):
    return f"{k} {it[0] if k == 1 else it[1]}"


def left(n, x, it, there=False):
    if there:
        return f"There are no {it[1]} left." if x == 0 else f"There {'is' if x == 1 else 'are'} {cnt(x, it)} left."
    return f"{n} has no {it[1]} left." if x == 0 else f"{n} has {cnt(x, it)} left."


GONE = [("ate", "eat"), ("sold", "sell"), ("used", "use"), ("lost", "lose"), ("gave away", "give away")]
DO = [("ate", "eat"), ("sold", "sell"), ("made", "make"), ("picked", "pick"), ("packed", "pack"), ("counted", "count"), ("used", "use")]


def rate(rng):
    """How many per second / minute / hour / day, alone or after a "how many are left" question that also mentions the time."""
    n, (p, his), it, (did, do), u = rng.choice(NAMES), rng.choice([("he", "his"), ("she", "her"), ("they", "their")]), rng.choice(ITEMS), rng.choice(DO), rng.choice(["second", "minute", "hour", "day"])
    t = rng.randint(2, 10)
    half = rng.random() < .25
    t = 2 if half else t
    b = 2 * rng.randint(1, 9) + 1 if half else t * rng.randint(1, 10)
    q = f"{b // 2} and a half" if half else b // t
    one = show([f"{b} / {t} = {q}"], f"{n} {did} {cnt(q, it) if q == 1 else f'{q} {it[1]}'} per {u}.")
    r = rng.random()
    if r < .2:
        go, unit = rng.choice([("walks", "km"), ("runs", "miles"), ("cycles", "km"), ("drives", "miles")])
        return [("user", f"{n} {go} {b} {unit} in {t} hours. " + rng.choice([f"How many {unit} per hour?", "How far is that in one hour?", f"What is {his} speed?"])), ("assistant", show([f"{b} / {t} = {q}"], f"{n} {go} {q} {unit} per hour."))]
    ask = [f"How many {it[1]} per {u}?", f"How many did {p} {do} per {u}?", f"How many is that each {u}?", f"What was {his} rate per {u}?", f"what is the rate per {u}", f"How many {it[1]} did {n} {do} every {u}?", f"how fast did {p} {do} them?"]
    if r < .55:
        return [("user", f"{n} {did} {b} {it[1]} in {t} {u}s. {rng.choice(ask)}"), ("assistant", one)]
    a = b + rng.choice([0, 1, 1, 2, 3, 4, 5, rng.randint(1, 20)])
    if (a, b) == (16, 15):                                                   # the owner's question is a test
        a += 2
    s, x = sub(a, b)
    did, do = rng.choice(GONE)
    ask = [f"How many {it[1]} per {u}?", f"How many did {p} {do} per {u}?", f"How many is that each {u}?", f"What was {his} rate per {u}?", f"what is the rate per {u}"]
    one = show([f"{b} / {t} = {q}"], f"{n} {did} {cnt(q, it) if q == 1 else f'{q} {it[1]}'} per {u}.")
    first = [("user", f"{n} had {a} {it[1]}. {p.capitalize()} {did} {b} in {t} {u}s. " + rng.choice(["How many are left?", f"How many {it[1]} are left?", f"What is left?", f"how many {it[1]} remain?", "How many does that leave?"])), ("assistant", show(s, left(n, x, it)))]
    return first if r < .72 else first + [("user", rng.choice(ask)), ("assistant", one)]


def story(rng, held=False):
    n, p, it = rng.choice(NAMES), rng.choice(["he", "she", "they"]), rng.choice(ITEMS)
    does = "do" if p == "they" else "does"
    W = word if rng.random() < .25 else str
    big = rng.random() < .22
    if held:
        op, t = held
        a, b = (rng.randint(5, 19), rng.randint(1, 4)) if op != "/" else (0, rng.randint(2, 6))
        b = rng.randint(2, 6) if op == "x" else b
        a = rng.randint(2, 6) if op == "x" else b * rng.randint(2, 6) if op == "/" else a
        s, v = OPS[op](a, b)
        return t.format(n=n, a=a, b=b, i=it[1]), show(s, v), v
    fix = lambda q: q.format(i=it[1], n=n, p=p).replace(f"does {p} ", f"{does} {p} ")
    r = rng.random()
    if r < .42:                                                             # take away, often down to nothing
        a = rng.randint(1, 20) if not big else rng.randint(21, 80)
        b = a if rng.random() < .2 else rng.randint(1, a)
        v = rng.choice(LOSE)
        obj = ("it" if a == 1 else rng.choice(["all of them", "them all"])) if b == a and rng.random() < .75 else W(b) + (f" of them" if rng.random() < .4 and a > b else "")
        act = v.format(o=obj) if "{o}" in v else f"{v} {obj}"
        have = rng.choice(["has", "had"])
        q = rng.choice([f"{n} {have} {W(a)} {it[0] if a == 1 else it[1]}. {p.capitalize()} {act if p != 'they' or not re.match(r'(sells|eats|loses|gives away|breaks|drops|uses|throws away|gives)', act) else 'lost ' + obj}. ",
                        f"{n} {have} {W(a)} {it[0] if a == 1 else it[1]} and {act}. ", f"There are {W(a)} {it[1]}. {n} takes {W(b)}. " if a > 1 else f"There is one {it[0]}. {n} takes it. "]) + fix(rng.choice(LEFT_Q))
        s, x = sub(a, b)
        return q, show(s, left(n, x, it, q.startswith("There"))), x
    if r < .68:
        a, b = (rng.randint(0, 20), rng.randint(1, 20)) if not big else (rng.randint(12, 80), rng.randint(10, 60))
        have = f"{n} has {W(a) if a else 'no'} {it[0] if a == 1 else it[1]}"
        q = rng.choice([f"{have}. {p.capitalize()} {rng.choice(GAIN[1::2])} {W(b)} more. ", f"{have} and {rng.choice(GAIN)} {W(b)} more. ", f"{have}. A friend gives {n} {W(b)} more. ", f"{n} has {W(a)} {it[1]} and {rng.choice([x for x in NAMES if x != n])} has {W(b)}. "]) + fix(rng.choice(NOW_Q[2:] if "and " in have else NOW_Q))
        s, x = add(a, b)
        both = re.search(r" and \w+ has ", q)
        return q, show(s, f"They have {cnt(x, it)} altogether." if both else f"{n} has {cnt(x, it)} now."), x
    if r < .8:
        a, b = rng.randint(2, 12), rng.randint(2, 12)
        box = rng.choice(["bags", "boxes", "jars", "plates", "packs"])
        one = {"bags": "bag", "boxes": "box", "jars": "jar", "plates": "plate", "packs": "pack"}[box]
        q = rng.choice([f"There are {W(a)} {box} with {W(b)} {it[1]} in each. How many {it[1]} are there?", f"{n} has {W(a)} {box}. Each {one} has {W(b)} {it[1]}. How many {it[1]} altogether?", f"One {it[0]} costs {W(b)} dollars. How much do {W(a)} {it[1]} cost?"])
        s, x = mul(a, b)
        return q, show(s, f"{W(a).capitalize() if W is word else a} {it[1]} cost {x} dollars." if "costs" in q else f"There are {x} {it[1]} altogether."), x
    if r < .95:
        b, k = rng.randint(2, 10), rng.randint(1, 10)
        q = rng.choice([f"{n} shares {W(b * k)} {it[1]} equally between {W(b)} friends. How many does each friend get?", f"{W(b * k).capitalize()} {it[1]} are put into {W(b)} equal groups. How many are in each group?", f"{n} splits {W(b * k)} {it[1]} into {W(b)} bags. How many go in each bag?",
                        f"{n} packs {W(b * k)} {it[1]} into boxes of {W(b)}. How many boxes is that?", f"{n} puts {W(b * k)} {it[1]} in groups of {W(b)}. How many groups are there?", f"{n} has {W(b * k)} {it[1]} and eats {W(b)} a day. How many days do they last?"])
        if "How many boxes" in q or "How many groups" in q or "How many days" in q:
            return q, show(div(b * k, b)[0], f"{n} fills {k} {'box' if k == 1 else 'boxes'}." if "boxes" in q else f"{'There is' if k == 1 else 'There are'} {k} {'group' if k == 1 else 'groups'}." if "groups of" in q else f"They last {k} {'day' if k == 1 else 'days'}."), k
        s, x = div(b * k, b)
        return q, show(s, f"Each friend gets {cnt(x, it)}." if "friend" in q else f"Each {'group' if 'equal groups' in q else 'bag'} has {cnt(x, it)}."), x
    a, b = rng.randint(2, 12), rng.randint(1, 8)                              # two steps
    c = rng.randint(1, a + b)
    x = a + b - c
    return (f"{n} has {W(a)} {it[1]}, {rng.choice(GAIN)} {W(b)} more, then {rng.choice(['loses', 'eats', 'sells', 'gives away'])} {W(c)}. " + fix(rng.choice(LEFT_Q[:4])),
            show([f"{a} + {b} = {a + b}", f"{a + b} - {c} = {x}"], left(n, x, it)), x)


INTRO = [[("user", "i need help with a math question"), ("assistant", "Sure! What's the question?")], [("user", "can you do maths?"), ("assistant", "Small sums, yes! Give me one.")], [("user", "hi"), ("assistant", "Hey! What's up?")],
         [("user", "i like painting"), ("assistant", "Painting is fun. What do you like to paint?")], [("user", "what is the capital of france"), ("assistant", "The capital of France is Paris.")]]
NEXT = ["and {e}?", "what about {e}?", "ok {e}", "how about {e}", "now {e}", "another one: {e}", "and whats {e}", "{e}?", "{e}", "cool, {e}", "nice. {e}", "next one, {e}", "then {e}", "thanks! what is {e}", "good. now do {e}", "ok now whats {e}?", "and then {e}?", "right, {e}", "yay. {e}?"]
CHAIN = [("+", ["plus {b}?", "now add {b}", "and plus {b}", "add {b} more", "and {b} more?", "what if i add {b}"]), ("-", ["minus {b}?", "now take away {b}", "and minus {b}"]), ("x", ["times {b}?", "now times that by {b}"])]


def build_maths(seed=0, n=30000):
    """[(conversation, raw)]: raw = keep the earlier worked replies whole in the history (as Major 1 sees them)."""
    rng, bad, out = random.Random(seed), held_pairs(), []
    while len(out) < n:
        r = rng.random()
        if r < .6:
            op = rng.choices("+-x/", weights=[30, 34, 20, 16])[0]
            a, b = operands(rng, op)
            if rng.random() < .3:
                op, a, b = drill(rng)
            if (op, a, b) in bad or (op in "+x" and (op, b, a) in bad):
                continue
            q, (s, v) = question(rng, op, a, b), OPS[op](a, b)
            conv = [("user", q), ("assistant", show(s, sentence(rng, op, a, b, v)))]
            if rng.random() < .42:                                              # "and 7 times 8?" or "now add 5"
                if isinstance(v, int) and 1 <= v <= 20 and rng.random() < .28:
                    o2, forms = rng.choice(CHAIN)
                    c = rng.randint(1, min(9, v))
                    s2, v2 = OPS[o2](v, c)
                    if o2 == "x" and v > 12:
                        continue
                    conv += [("user", rng.choice(forms).format(b=c)), ("assistant", show(s2, sentence(rng, o2, v, c, v2)))]
                else:
                    o2 = rng.choice("+-x/")
                    c, d = operands(rng, o2)
                    if (o2, c, d) in bad or (o2 in "+x" and (o2, d, c) in bad):
                        continue
                    s2, v2 = OPS[o2](c, d)
                    conv += [("user", rng.choice(NEXT).format(e=rng.choice(FORMS[o2]).format(a=c, b=d))), ("assistant", show(s2, sentence(rng, o2, c, d, v2)))]
        elif r < .7:
            q, a = special(rng)
            conv = [("user", q), ("assistant", a)]
        elif r < .78:
            conv = rate(rng)
        else:
            q, a, _ = story(rng)
            conv = [("user", rng.choice(["", "", "", "another one: ", "ok so ", "try this: "]) + q), ("assistant", a)]
        if rng.random() < .15:
            conv = list(rng.choice(INTRO)) + conv
        out.append(conv)
    return out


# ------------------------------------------------------------------ short follow-ups to a factual question
SHORT = ["what about {x}?", "What about {x}", "how about {x}?", "how about {x}", "and {x}?", "and {x}", "ok and {x}?", "{x}?", "now {x}", "what about {x} then?", "and what about {x}?", "same for {x}?"]
HELD_X = {"germany", "spain", "japan", "romeo and juliet", "an ant", "a dog", "brazil", "greece", "egypt", "a hexagon", "a piano", "gold", "dracula", "a tiger", "isaac newton", "canada", "a horse", "big", "mars", "cleopatra"}
REL = [(r"who wrote (.+)", "who wrote {x}"), (r"how many legs does (.+) have", "how many legs {x} has"), (r"what is a baby (.+) called", "what a baby {x} is called"), (r"how many sides does (.+) have", "how many sides {x} has"),
       (r"what is the chemical symbol for (.+)", "the symbol for {x}"), (r"where is (.+)", "where {x} is"), (r"what is the opposite of (.+)", "the opposite of {x}"), (r"what do (.+) eat", "what {x} eat"), (r"what is a group of (.+) called", "what a group of {x} is called"),
       (r"who painted (.+)", "who painted {x}"), (r"who invented (.+)", "who invented {x}"), (r"how many strings does (.+) have", "how many strings {x} has"), (r"what is the currency of (.+)", "the currency of {x}"),
       (r"what language do people speak in (.+)", "the language of {x}"), (r"what is the plural of (.+)", "the plural of {x}"), (r"where do (.+) live", "where {x} live"), (r"who was the first person (.+)", "the first person {x}"), (r"what is (.+) made from", "what {x} is made from")]


def groups():
    """relation -> [(subject, a full question, the answer, what is being asked)]"""
    G, never = {}, e20.never_trained()
    put = lambda k, *v: G.setdefault(k, []).append(v)
    for f in e20.facts():
        if f["id"] in never:
            continue
        k, name = f["kind"], f["id"].split(":", 1)[1]
        if k == "cap":
            put("cap", name, f["q"], f["a"], f"the capital of {name}")
        elif k == "cont":
            put("cont", name, f["q"][:2], f["a"], f"what continent {name} is in")
        elif k == "def":
            put("def", name, f["q"][:5], f["a"], f"what {name} is")
        elif k == "who":
            put("who", name, f["q"][:4], f["a"], f"who {name} was")
        elif k == "qa":
            for rx, ask in REL:
                m = re.fullmatch(rx, f["q"][0])
                if m:
                    put(rx, m.group(1), f["q"][:1], f["a"], ask.format(x=m.group(1)))
                    break
    return {k: v for k, v in G.items() if len(v) >= 2}


def build_follow(seed=0, n=14000, held=False):
    """[(history, last user message, reply, asks)]. The subject of a short follow-up is never one of HELD_X (tests use those)."""
    rng, G = random.Random(seed), groups()
    keys = list(G)
    w = [{"cap": 9, "def": 4, "who": 3, "cont": 2.5}.get(k, min(2.0, len(G[k]) / 4)) for k in keys]
    out = []
    while len(out) < n:
        g = G[rng.choices(keys, weights=w)[0]]
        pool = [x for x in g if (x[0].lower() in HELD_X) == held] if held else [x for x in g if x[0].lower() not in HELD_X]
        if not pool:
            continue
        first, steps = rng.choice(g), rng.choice([1, 1, 1, 2])
        hist = [("user", rng.choice(first[1])), ("assistant", first[2])]
        used = {first[0]}
        for k in range(steps):
            c = [x for x in pool if x[0] not in used]
            if not c:
                break
            x = rng.choice(c)
            used.add(x[0])
            sx = x[0].lower() if rng.random() < .6 else x[0]
            u = rng.choice(SHORT).format(x=sx)
            if k == steps - 1 or len(c) == 1:
                out.append((hist, u, x[2], x[3].lower()))
                break
            hist = hist + [("user", u), ("assistant", x[2])]
    return out


# "what about ..." that is NOT a quiz: after ordinary chat it changes or continues the topic
CHAT_PRE = [("i like painting", "Painting is a nice hobby. What do you like to paint?"), ("i had pasta today", "Pasta is always good. Did you make it yourself?"), ("im bored", "Let's fix that! What do you feel like doing?"), ("i went hiking", "Hiking sounds great. Where did you go?"),
            ("what should i do today", "How about a walk and a good book?"), ("i love jazz", "Jazz is great. Who do you like to listen to?"), ("what should i eat", "How about a warm soup?"), ("my day was long", "That sounds tiring. What happened?")]
CHAT_X = [("music", "Music is fun! What do you like to listen to?"), ("movies", "Movies are great for that. What's a good one you've seen?"), ("you", "I'm a small chat model, so chatting is my whole day! What else are you into?"), ("drawing", "Drawing is fun too. Do you draw people or places?"),
          ("swimming", "Swimming is a good one! Do you go to a pool or the sea?"), ("pizza", "Pizza is always a good idea. What toppings do you like?"), ("a nap", "A nap sounds perfect. Even twenty minutes helps."), ("board games", "Board games are fun! Do you have a favorite?"),
          ("cooking", "Cooking is a nice way to relax. What would you make?"), ("tomorrow", "Tomorrow works too! What would you like to do?"), ("reading", "Reading is lovely. What kind of books do you like?"), ("football", "Football is fun! Do you play or watch?")]


def build_contrast(seed=0, n=1800):
    rng, out = random.Random(seed), []
    for _ in range(n):
        (u, a), (x, r) = rng.choice(CHAT_PRE), rng.choice(CHAT_X)
        out.append([("user", u), ("assistant", a), ("user", rng.choice(["what about {x}?", "how about {x}?", "and {x}?", "what about {x}"]).format(x=x)), ("assistant", r)])
    return out


# ------------------------------------------------------------------ E22: "can you do math?", and owning up to words that made no sense
MATH_Q = ["can you do math?", "can you do maths?", "can you do math", "do you know math?", "are you good at math?", "can you help me with math?", "can you solve math problems?", "can you do sums?", "can you add numbers?", "can you do addition?", "can you do multiplication?",
          "can you count?", "do you do math?", "how good are you at maths?", "can u do math", "could you do some math for me?", "are you able to do maths?", "can you calculate things?", "can you help with my math homework?", "do you like math?", "is math something you can do?"]
MATH_A = ["Yes, simple maths! I can add, subtract, multiply and divide small numbers. What would you like to work out?", "I can do small sums and short story problems. Bigger numbers trip me up, so check those. Want to try one?", "Yes, as long as the numbers are small. Give me one and I'll show my working.",
          "I can, up to a point. Small numbers are best, and I can try hundreds too, but I do make mistakes. What's the sum?", "Yes! Plus, minus, times and divide are all fine with small numbers. What have you got?"]
CAN_Q = ["what can you do?", "what are you able to do?", "what can you help with?", "what do you do?", "so what can you do"]
CAN_A = ["I can chat, answer simple questions, do small sums and help you think of ideas. What would you like to try?", "I'm good for a chat, simple facts and small sums. I'm a tiny model, so I get things wrong sometimes. What's on your mind?", "I can talk about your day, explain simple things and work out small sums. Where should we start?"]
CODE_Q = ["can you write code?", "can you code?", "can you make me an app?", "can you fix my python code?", "do you know javascript?", "can you program?"]
CODE_A = ["Not really. Code isn't something I do well. I'm better at chatting, simple questions and small sums.", "I can't write code reliably, sorry. I can talk through the idea in plain words, though."]


def build_ability(seed=0, n=1500):
    """[(conversation, asks)]"""
    rng, out = random.Random(seed), []
    for _ in range(n):
        Q, A, asks = rng.choices([(MATH_Q, MATH_A, "if I can do maths"), (CAN_Q, CAN_A, "what I can do"), (CODE_Q, CODE_A, "if I can write code")], weights=[6, 2, 2])[0]
        pre = rng.choice([[], [], [("user", rng.choice(["hi", "hello", "hey", "yo"])), ("assistant", rng.choice(["Hey! What's up?", "Hi! How's it going?", "Hello! What's on your mind?"]))], list(INTRO[3])])
        out.append((pre + [("user", rng.choice(Q)), ("assistant", rng.choice(A))], asks))
    return out


ODD_A = "velvet wooden silent frozen yellow sleepy square liquid glass hollow salty folded electric woolly invisible crunchy backwards plastic dusty melted striped magnetic".split()
ODD_N = "spoon carpet ladder pillow bucket candle pencil button curtain teapot blanket engine pocket mirror hammer basket whistle feather napkin doorbell magnet umbrella".split()
# what the user said, Major's odd reply, what Major meant
ODD = [("i love noodles", "Noodles are great. Do you like them {p}?", "if you like them spicy"), ("i had soup for lunch", "Soup is lovely. Was it {p}?", "what kind of soup it was"), ("i like painting", "Painting is fun. Do you paint with a {p}?", "what you like to paint"),
       ("i went to the beach", "The beach is great. Did you bring the {p}?", "if you went swimming"), ("i got a new cat", "Cats are lovely. Does it have a {p}?", "what your cat is called"), ("im tired", "That sounds rough. Maybe try a {p}.", "that a nap might help"),
       ("i play football", "Football is fun. Do you play {p}?", "what position you play"), ("i watched a movie", "Nice! Was it a {p} movie?", "if it was any good"), ("i like reading", "Reading is great. Do you read {p} books?", "what kind of books you like"), ("im bored", "Let's fix that. How about a {p}?", "that a walk could be nice"),
       ("i baked bread", "Fresh bread is the best. Did you add the {p}?", "if it turned out well"), ("i play piano", "The piano is lovely. Do you play the {p} songs?", "what songs you play"), ("its raining here", "Rain can be cozy. Do you have a {p}?", "if you are staying in"), ("i like pizza", "Pizza is a classic. Do you like it {p}?", "what toppings you like")]
ODD_Q = ["what {p}?", "what {p}", "what is {p}?", "whats a {p}", "huh? {p}?", "{p}?", "what do you mean {p}?", "what do you mean by {p}", "{p}?? what", "what does {p} mean", "a {p}? what is that", "huh"]
ODD_R = ["Sorry, that came out wrong. I meant to {v} {m}.", "Oops, that made no sense. I was trying to {v} {m}.", "Ignore that, I got my words mixed up. I wanted to {v} {m}.", "My mistake, {p} isn't a real thing. I meant to {v} {m}."]


def build_repair(seed=0, n=3600):
    """[(conversation, asks)]: two thirds odd words Major has to take back, one third real things it mentioned and can explain"""
    rng, out, never = random.Random(seed), [], e20.never_trained()
    D = [(f["id"].split(":", 1)[1], f["a"]) for f in e20.facts() if f["kind"] == "def" and f["id"] not in never]
    for _ in range(n):
        if rng.random() < .64:
            u, a, m = rng.choice(ODD)
            p = f"{rng.choice(ODD_A)} {rng.choice(ODD_N)}"
            r = rng.choice(ODD_R).format(p=p, m=m, v="say" if m.startswith("that ") else "ask")
            out.append(([("user", u), ("assistant", a.format(p=p)), ("user", rng.choice(ODD_Q).format(p=p)), ("assistant", r)], f"what I meant by {p}"))
        else:
            x, a = rng.choice(D)
            u = rng.choice(["im bored", "tell me something", "lets talk", "what should we talk about", "pick a topic"])
            out.append(([("user", u), ("assistant", rng.choice(["We could talk about {x}. Does that sound fun?", "How about {x}? That could be interesting.", "Have you ever thought about {x}?"]).format(x=x)),
                         ("user", rng.choice(["what is {x}?", "whats {x}", "{x}? what is that", "what is {x}"]).format(x=x)), ("assistant", a)], f"what {x} is"))
    return out
