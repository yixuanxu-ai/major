"""E23: sums for a model with a calculator (engine/include/nd_calc.h). The model writes the sum, the engine writes the result, the model says it in a sentence:
    Thinking: 763 + 918 = 1681
    Answer: 763 plus 918 is 1681.
So the data is about choosing and copying the right numbers, at any size. Results carry no loss (tools/build_e23.py). Held out: the wordings and situations of evals/e21_test and evals/e22_test."""
from __future__ import annotations

import random
import re

from .e21 import FORMS, HELD_WRAP, INTRO, ITEMS, NAME, NAMES, WRAP, cnt, held_pairs, left, show, word
from .sample import calc

WRAPS = WRAP + ["my teacher asked me {e}", "for homework i need {e}", "i need to know {e}", "{e} please", "help me with {e}", "the question is {e}", "my brother says he knows {e}, do you?", "ok so {e}", "im stuck on {e}", "whats the answer to {e}", "{e}, go", "give me {e}", "number 4 is {e}", "first one: {e}",
                "quick question, what is {e}", "can you tell me what {e} is?", "do {e}", "im doing my sums, whats {e}", "it says here {e}. what is that?", "find {e}"]
assert not set(WRAPS) & set(HELD_WRAP)
VERBS = {"+": ["add {a} and {b}", "add {b} to {a}", "add {a} and {b} together"], "-": ["subtract {b} from {a}", "take {b} away from {a}", "take {b} from {a}"], "x": ["multiply {a} by {b}", "multiply {a} and {b}", "times {a} by {b}"], "/": ["divide {a} by {b}", "split {a} by {b}"]}


def res(a, op, b):
    r = calc(f"{a} {op} {b} =").strip()
    assert r, (a, op, b)
    return r


def say_n(n):
    """a number in words, up to 999"""
    return word(n) if n <= 100 else f"{word(n // 100)} hundred" + (f" and {word(n % 100)}" if n % 100 else "")


def num(rng):
    r = rng.random()
    return rng.randint(0, 20) if r < .3 else rng.randint(10, 99) if r < .58 else rng.randint(100, 999) if r < .83 else rng.randint(1000, 9999) if r < .94 else rng.randint(10000, 999999)


def typed(rng, n, words):
    return say_n(n) if words and n < 1000 else f"{n:,}" if n >= 1000 and rng.random() < .3 else str(n)


def sentence(rng, a, op, b, r):
    if r == "undefined":
        return "You can't divide by 0."
    is_ = "is about" if op == "/" and "." in r and len(r.split(".")[1]) == 2 else rng.choice(["is", "is", "is", "equals"])
    return f"{a} {NAME[op]} {b} {is_} {r}."


def one(rng, bad):
    while True:
        op = rng.choices("+-x/", weights=[27, 29, 26, 18])[0]
        a, b = num(rng), num(rng)
        if op == "-" and a < b and rng.random() < .93:
            a, b = b, a
        if op == "/":
            b = rng.randint(1, 12) if rng.random() < .75 else rng.randint(2, 99)
            a = b * rng.randint(0, 40) if rng.random() < .75 else a
            if rng.random() < .01:
                b = 0
        if (op, a, b) not in bad and not (op in "+x" and (op, b, a) in bad):
            return a, op, b


def ask(rng, a, op, b):
    w = rng.random() < .25
    A, B = typed(rng, a, w), typed(rng, b, w)
    if rng.random() < .16:
        e = rng.choice(VERBS[op]).format(a=A, b=B)
        return e if rng.random() < .6 else f"can you {e}?"
    return rng.choice(WRAPS).format(e=rng.choice([f for f in FORMS[op] if " " in f or not w]).format(a=A, b=B))


line = lambda a, op, b: f"{a} {op} {b} = {res(a, op, b)}"
NEXT = ["and {e}?", "what about {e}?", "ok {e}", "how about {e}", "now {e}", "another one: {e}", "and whats {e}", "{e}?", "{e}", "cool, {e}", "nice. {e}", "next one, {e}", "then {e}", "thanks! what is {e}", "good. now do {e}", "ok now whats {e}?", "and then {e}?", "right, {e}", "great, what is {e}", "perfect. {e}"]
MORE = [("+", ["plus {b}?", "now add {b}", "and plus {b}", "add {b} more", "and {b} more?", "what if i add {b}", "add {b} to that"]), ("-", ["minus {b}?", "now take away {b}", "and minus {b}", "take {b} off that", "now subtract {b}"]), ("x", ["times {b}?", "now times that by {b}", "multiply that by {b}"]), ("/", ["divided by {b}?", "now divide that by {b}", "split that by {b}"])]

# Situations: (sign, text, answer). a and b are always given in the order the sum needs them; {n} a name, {m} another, {i}/{I} one/many things.
S = [("-", "{n} had {a} {I}. {P} {lost} {b}.", "L"), ("-", "{n} has {a} {I} and {lost} {b} of them.", "L"), ("-", "There were {a} {I} in the box. {n} took {b}.", "T"), ("-", "{a} {I} were on the table and {b} fell off.", "T"), ("-", "A shop had {a} {I} and sold {b}.", "T"), ("-", "{n} picked {a} {I} but {b} were bad, so {p} threw those out.", "L"),
     ("-", "{n} needs {a} {I} and already has {b}. How many more does {n} need?", "{n} needs {r} more {I}."), ("-", "{n} has {a} {I} and {m} has {b}. How many more does {n} have?", "{n} has {r} more {I} than {m}."), ("-", "A book has {a} pages and {n} has read {b}. How many pages are left to read?", "There are {r} pages left to read."),
     ("-", "{n} has {a} dollars and spends {b}. How much money is left?", "{n} has {r} dollars left."), ("-", "A bus has {a} people on it and {b} get off. How many people are on the bus now?", "There are {r} people on the bus now."), ("-", "{n} is {a} and {m} is {b}. How much older is {n}?", "{n} is {r} years older than {m}."),
     ("+", "{n} has {a} {I}. {P} {got} {b} more.", "N"), ("+", "{n} has {a} {I} and {got} {b} more.", "N"), ("+", "{n} had {a} {I}, then a friend gave {n} {b}.", "N"), ("+", "{n} has {a} {I} and {m} has {b}. How many do they have together?", "They have {r} {I} together."), ("+", "{n} found {a} {I} on Monday and {b} on Tuesday. How many is that in total?", "{n} found {r} {I} in total."),
     ("+", "{n} scored {a} points in one game and {b} in the next. How many points altogether?", "{n} scored {r} points altogether."), ("+", "There are {a} red {I} and {b} blue {I}. How many {I} are there?", "There are {r} {I} in total."), ("+", "A bus has {a} people on it and {b} more get on. How many people now?", "There are {r} people on the bus now."),
     ("+", "{n} walked {a} km in the morning and {b} km in the evening. How far is that?", "{n} walked {r} km in total."), ("+", "{n} paid {a} dollars for shoes and {b} dollars for a hat. How much did {p} spend?", "{n} spent {r} dollars."), ("+", "{n} read {a} pages yesterday and {b} today. How many pages is that?", "{n} read {r} pages."),
     ("x", "There are {a} bags with {b} {I} in each. How many {I} are there?", "There are {r} {I} in total."), ("x", "{n} has {a} boxes. Each box has {b} {I}. How many {I} altogether?", "{n} has {r} {I} altogether."), ("x", "One {i} costs {b} dollars. How much do {a} {I} cost?", "{a} {I} cost {r} dollars."), ("x", "{n} reads {b} pages a day for {a} days. How many pages is that?", "{n} reads {r} pages."),
     ("x", "There are {a} tables with {b} chairs at each one. How many chairs are there?", "There are {r} chairs."), ("x", "{n} earns {b} dollars an hour and works {a} hours. How much does {n} earn?", "{n} earns {r} dollars."), ("x", "{a} children each get {b} {I}. How many {I} is that?", "That is {r} {I}."), ("x", "A week has 7 days. How many days are in {a} weeks?", "There are {r} days in {a} weeks."),
     ("/", "{n} shares {a} {I} equally between {b} friends. How many does each friend get?", "Each friend gets {r} {I}."), ("/", "{a} {I} are put into {b} equal groups. How many are in each group?", "Each group has {r} {I}."), ("/", "{n} packs {a} {I} into boxes of {b}. How many boxes is that?", "{n} fills {r} boxes."), ("/", "{n} puts {a} {I} in groups of {b}. How many groups are there?", "There are {r} groups."),
     ("/", "{n} has {a} {I} and eats {b} a day. How many days do they last?", "They last {r} days."), ("/", "{b} friends split a bill of {a} dollars. How much does each one pay?", "Each friend pays {r} dollars."), ("/", "{a} children get into teams of {b}. How many teams are there?", "There are {r} teams."), ("/", "{a} chairs are set out with {b} in every row. How many rows does that make?", "That makes {r} rows."),
     ("/", "{n} {did} {a} {I} in {b} {u}s. How many {I} per {u}?", "{n} {did} {r} {I} per {u}."), ("/", "{n} {did} {a} {I} in {b} {u}s. How many is that each {u}?", "{n} {did} {r} {I} each {u}."), ("/", "{n} {did} {a} {I} in {b} {u}s. What was {his} rate per {u}?", "{n} {did} {r} {I} per {u}."), ("/", "{n} drives {a} km in {b} hours. How many km per hour?", "{n} drives {r} km per hour.")]
LEFT_Q = ["How many are left?", "How many {I} are left?", "How many {I} does {n} have now?", "how many left?", "What is left?", "How many remain?", "how many {I} remain", "How many does that leave?"]
NOW_Q = ["How many does {n} have now?", "How many {I} does {n} have now?", "How many in total?", "how many now?", "How many {I} is that altogether?"]
LOST, GOT, DID = ["lost", "sold", "ate", "gave away", "broke", "dropped", "used", "threw away"], ["bought", "found", "got", "picked", "made", "won"], ["ate", "sold", "made", "picked", "packed", "counted", "used"]


def story(rng):
    """-> conversation (one or two questions)"""
    op, t, ans = rng.choice(S)
    n, m = rng.sample(NAMES, 2)
    p, his = rng.choice([("he", "his"), ("she", "her"), ("they", "their")])
    i, u = rng.choice(ITEMS), rng.choice(["second", "minute", "hour", "day"])
    big = rng.random() < .25
    hi = 900 if big else 30
    a, b = rng.randint(1, hi), rng.randint(1, hi)
    if "older" in t:
        a, b = rng.randint(2, 80), rng.randint(1, 79)
    if op == "-":
        a, b = (a, a) if rng.random() < .14 and ans in "LT" else (max(a, b) + (a == b), min(a, b))
    if op == "x":
        a, b = rng.randint(2, 40 if big else 12), rng.randint(2, 60 if big else 12)
    if op == "/":
        b = rng.randint(2, 12)
        a = b * rng.randint(2, 60 if big else 12) if rng.random() < .85 or "{u}" not in t else 2 * rng.randint(2, 15) + 1
        b = 2 if a % b else b
    B = 7 if "A week has" in t else b
    W = say_n if rng.random() < .22 else str
    r = res(a, op, B)
    f = dict(n=n, m=m, p=p, P=p.capitalize(), his=his, i=i[0], I=i[1], u=u, lost=rng.choice(LOST), got=rng.choice(GOT), did=rng.choice(DID))
    q = t.format(a=W(a), b=W(b), **f)
    if a == 1 and op in "+-":
        q = re.sub(rf"\b(1|one) {i[1]}\b", lambda k: f"{k[1]} {i[0]}", q, count=1).replace("There were", "There was")
    if a == b and op == "-" and rng.random() < .75 and "lost}" in t:
        q = re.sub(rf"({f['lost']}) {re.escape(W(b))}( of them)?\.", lambda k: f"{k[1]} {'it' if a == 1 else rng.choice(['all of them', 'them all'])}.", q)
    tail = ""
    timed = op == "-" and ans == "L" and a != b and b > 1 and rng.random() < .3       # "... in 2 seconds": a number that this question does not need
    if timed:
        tm = rng.choice([x for x in range(2, 11) if b % x == 0] or [2])
        timed = b % tm == 0 or tm == 2
        q = re.sub(r"\.$", f" in {tm} {u}s.", q)
    if ans in "LTN":
        tail = " " + rng.choice(NOW_Q if ans == "N" else LEFT_Q).format(**f)
    if ans == "T":
        tail = tail.replace(f"does {n} have now", "are left")
    x = int(r) if ans in "LTN" else 0
    A = left(n, x, i, ans == "T") if ans in "LT" else f"{n} has {cnt(x, i)} now." if ans == "N" else ans.format(a=a, b=b, r=r, **f)
    A = re.sub(r"\b1 (more )?(%s|pages|boxes|groups|teams|rows|dollars|years|points|people|days)\b" % i[1], lambda k: f"1 {k[1] or ''}" + (i[0] if k[2] == i[1] else {"boxes": "box", "people": "person"}.get(k[2], k[2][:-1])), A).replace("There are 1 ", "There is 1 ").replace(" 0 ", " no ") if not A[0].isdigit() else A
    conv = [("user", rng.choice(["", "", "", "", "another one: ", "ok so ", "try this: ", "word problem: "]) + q + tail), ("assistant", show([line(a, op, B)], A))]
    if timed and rng.random() < .6:                                                     # and then the question that does need it
        r2 = res(b, "/", tm)
        conv += [("user", rng.choice([f"how many per {u}?", f"What was {his} rate per {u}?", f"How many is that each {u}?", f"what is the rate per {u}", f"so how many {i[1]} per {u}", f"how fast was that per {u}?"])), ("assistant", show([line(b, "/", tm)], f"{n} {f['lost']} {cnt(int(r2), i) if r2.isdigit() else f'{r2} {i[1]}'} per {u}."))]
    elif ans == "N" and rng.random() < .12:                                             # two steps
        c = rng.randint(1, x)
        conv = [("user", q.rstrip(".") + f", then {rng.choice(LOST)} {W(c)}. " + rng.choice(LEFT_Q).format(**f)), ("assistant", show([line(a, "+", b), line(x, "-", c)], left(n, x - c, i)))]
    return conv


def special(rng):
    r, n = rng.random(), rng.randint(1, 500) if rng.random() < .4 else rng.randint(1, 20)
    if r < .3:
        return rng.choice(["what is double {n}", "double {n}", "whats twice {n}?"]).format(n=n), show([line(n, "x", 2)], f"Double {n} is {2 * n}.")
    if r < .55:
        return rng.choice(["what is half of {n}", "half of {n}?", "whats half of {n}"]).format(n=n), show([line(n, "/", 2)], f"Half of {n} is {res(n, '/', 2)}.")
    if r < .68:
        return rng.choice(["what is {n} squared", "{n} squared?"]).format(n=n), show([line(n, "x", n)], f"{n} squared is {n * n}.")
    if r < .93:
        a, b, c = (rng.randint(1, 99) for _ in range(3))
        o1, o2 = rng.choice(["++", "++", "+-", "-+"])
        a, b = (max(a, b), min(a, b)) if o1 == "-" else (a, b)
        x = int(res(a, o1, b))
        c = min(c, x) if o2 == "-" else c
        w = rng.random() < .5
        return rng.choice(WRAPS).format(e=f"{a} {NAME[o1] if w else o1} {b} {NAME[o2] if w else o2} {c}"), show([line(a, o1, b), line(x, o2, c)], f"{a} {NAME[o1]} {b} {NAME[o2]} {c} is {res(x, o2, c)}.")
    a, b = rng.randint(10 ** 10, 10 ** 13), rng.randint(2, 10 ** 11)                     # more than the calculator takes
    op = rng.choice("+-x/")
    return rng.choice(WRAPS).format(e=rng.choice(FORMS[op]).format(a=a, b=b)), "Thinking: that number is too long for my calculator.\nAnswer: That number is too long for me. A bigger calculator will do it."


# ------------------------------------------------------------------ several steps (E24)
def money(r):
    """a calculator result as a price: 16.5 -> $16.50, 3 -> $3"""
    return f"${r}0" if re.fullmatch(r"\d+\.\d", str(r)) else f"${r}"


def price(rng, hi=20):
    r = rng.random()
    return str(rng.randint(1, hi)) if r < .4 else f"{rng.randint(0 if r > .95 else 1, hi)}.{rng.choice(['50', '50', '25', '75', '99', '95', '20', '10', '80', f'{rng.randint(1, 99):02d}'])}"


SLANG = ["", "", "", "", "", "", " please", " thanks", " fr", " lol", " help", " pls", " asap", " no joke"]
GOODS = [("notebook", "notebooks"), ("pen", "pens"), ("sandwich", "sandwiches"), ("drink", "drinks"), ("ticket", "tickets"), ("mug", "mugs"), ("shirt", "shirts"), ("donut", "donuts"), ("apple", "apples"), ("toy", "toys"), ("candle", "candles"), ("coffee", "coffees"), ("book", "books"), ("plant", "plants"), ("card", "cards"), ("hat", "hats"), ("burger", "burgers"), ("pack of gum", "packs of gum")]


def shop(rng):
    """prices and change: one to four steps"""
    n, (x, y) = rng.choice(NAMES), rng.sample(GOODS, 2)
    p = rng.choice(["he", "she", "they"])
    me = rng.random() < .25
    who, P, V = ("I", "I", "") if me else (n, p.capitalize(), "s")
    v = "" if me or p == "they" else "s"
    k, m = rng.randint(2, 9), rng.randint(1, 6)
    a, b = price(rng, 12), price(rng, 8)
    it = lambda c, g: f"{c} {g[0] if c == 1 else g[1]}"
    each = lambda c, q: f"${q}" + (rng.choice([" each", " each", " apiece"]) if c > 1 else "")
    buy = rng.choice(["buy", "get", "order"]) + V
    s1, t1 = line(k, "x", a), res(k, "x", a)
    r = rng.random()
    if r < .22:                                                              # k things at one price
        q = rng.choice([f"{who} {buy} {it(k, x)} for {each(k, a)}. How much is that?", f"One {x[0]} is ${a}. How much are {it(k, x)}?", f"a {x[0]} is ${a} and i buy {k}. how much is that?", f"{it(k, x)} at ${a} each, whats the total"])
        return q, [s1], f"{it(k, x).capitalize()} cost {money(t1)}."
    if r < .4:                                                               # two things, one of each
        st, t = line(a, "+", b), res(a, "+", b)
        return rng.choice([f"{who} {buy} a {x[0]} for ${a} and a {y[0]} for ${b}. What is the total?", f"a {x[0]} costs ${a} and a {y[0]} costs ${b}. how much for both?"]), [st], f"The total is {money(t)}."
    bills = [5, 10, 20, 50, 100, 200]
    if r < .6:                                                               # change from one kind
        pay = next(z for z in bills if z >= float(t1))
        q = f"{who} {buy} {it(k, x)} for {each(k, a)} and pay{V} with a ${pay} bill. " + rng.choice(["How much change?", f"How much change {'do I' if me else 'does ' + n} get?", "What is the change?"])
        return q, [s1, line(pay, "-", t1)], f"{'You get' if me else n + ' gets'} {money(res(pay, '-', t1))} back."
    s2, t2 = ([line(m, "x", b)], res(m, "x", b)) if m > 1 else ([], b)
    tot = res(t1, "+", t2)
    S3 = [s1] + s2 + [line(t1, "+", t2)]
    q = f"{who} {buy} {it(k, x)} for {each(k, a)} and {it(m, y)} for {each(m, b)}. "
    if r < .76:
        return q + rng.choice(["How much is that altogether?", "What is the total?", f"How much {'do I' if me else 'does ' + n} pay?"]), S3, f"The total is {money(tot)}."
    pay = next(z for z in bills if z >= float(tot))
    q += rng.choice([f"{P} pay{v} with a ${pay} bill. ", f"{P} hand{v} over ${pay}. ", f"{P} {'have' if not v else 'has'} ${pay}. "]) + rng.choice([f"How much change {'do I' if me else 'does ' + n} get?", "What is the change?", "How much is left over?", "how much change is that?"])
    return q, S3 + [line(pay, "-", tot)], f"{'You get' if me else n + ' gets'} {money(res(pay, '-', tot))} back."


def chain(rng):
    """5 plus 9 minus 3 plus 12, with times and divide first"""
    k, hi = rng.choice([3, 3, 4, 4, 5]), rng.choice([12, 30, 99, 400])
    mixed = rng.random() < .25
    v, ops, w = [rng.randint(1, hi)], [], rng.random() < .55
    run = v[0]
    for _ in range(k - 1):
        o = rng.choice("+-")
        c = rng.randint(1, hi)
        if o == "-" and run < c:
            o = "+"
        run = run + c if o == "+" else run - c
        ops.append(o); v.append(c)
    if mixed:
        j = rng.randrange(len(ops)); ops[j] = "x"; v[j], v[j + 1] = rng.randint(2, 12), rng.randint(2, 12)
    text = str(v[0]) + "".join(f" {NAME[o] if w else o} {c}" for o, c in zip(ops, v[1:]))
    names = str(v[0]) + "".join(f" {NAME[o]} {c}" for o, c in zip(ops, v[1:]))
    steps, v, ops = [], [str(z) for z in v], list(ops)
    while ops:
        j = ops.index("x") if "x" in ops else 0
        steps.append(line(v[j], ops[j], v[j + 1]))
        v[j:j + 2] = [res(v[j], ops[j], v[j + 1])]; ops.pop(j)
    return rng.choice(WRAPS).format(e=text), steps, f"{names} is {v[0]}."


def events(rng):
    """has 12, buys 8 more, loses 5, then finds 3"""
    n, i = rng.choice(NAMES), rng.choice(ITEMS)
    x = rng.randint(3, rng.choice([15, 40, 200]))
    past = rng.random() < .5
    q, steps, dot = f"{n} {'had' if past else 'has'} {x} {i[1]}", [], rng.random() < .5
    k = rng.choice([2, 2, 3, 3, 4])
    for j in range(k):
        up = rng.random() < .5 or x < 2
        c = rng.randint(1, max(2, x // 2 if x > 5 else 3)) if up else rng.randint(1, x)
        verb = rng.choice([("bought", "buys"), ("found", "finds"), ("got", "gets"), ("won", "wins"), ("made", "makes")] if up else [("lost", "loses"), ("sold", "sells"), ("ate", "eats"), ("gave away", "gives away"), ("broke", "breaks"), ("used", "uses")])[0 if past else 1]
        steps.append(line(x, "+" if up else "-", c)); x = x + c if up else x - c
        lead = (". Then " + n if j else f". {n}") if dot else (", then" if j == k - 1 else ",")
        q += f"{lead} {verb} {c}" + (" more" if up and rng.random() < .6 else "")
    return q + ". " + rng.choice(["How many are left?", f"How many {i[1]} does {n} have now?", "how many now?", f"How many does {n} have?", f"How many {i[1]} is that?"]), steps, f"{n} has no {i[1]} left." if x == 0 else f"{n} has {cnt(x, i)} now."


def steps(rng):
    q, st, a = rng.choices([shop, chain, events], weights=[46, 28, 26])[0](rng)
    return [("user", q.rstrip() + rng.choice(SLANG) if rng.random() < .5 else q), ("assistant", show(st, a))]


SURE = ["are you sure?", "are you sure", "you sure?", "is that right?", "really?", "sure about that?", "r u sure", "are you sure its {v}", "is it really {v}?", "check again", "double check that"]
NOPE = ["no its {w}", "i think its {w}", "isnt it {w}?", "my friend says {w}", "wrong, its {w}", "thats not right"]


def doubted(rng, conv):
    """someone questions the answer: do the same sum again and keep the answer"""
    t = conv[-1][1]
    if "Answer:" not in t or "= " not in t:
        return conv
    work, a = t.split("\nAnswer: ")
    v = re.findall(r"= (-?[\d.]+)", work)
    if not v:
        return conv
    v = v[-1]
    if rng.random() < .62:
        u, r = rng.choice(SURE).format(v=v), rng.choice(["Yes, I checked again. {a}", "Yes, I'm sure. {a}", "I worked it out again and got the same. {a}"])
    else:
        w = int(float(v)) + rng.choice([-10, -5, -2, -1, 1, 2, 5, 10])
        u, r = rng.choice(NOPE).format(w=w), rng.choice(["I checked again and still get the same. {a}", "I don't think so. {a}", "I get something else. {a}"])
    return conv + [("user", u), ("assistant", f"{work}\nAnswer: {r.format(a=a)}")]


def build_maths(seed=0, n=52000):
    rng, bad, out = random.Random(seed), held_pairs(), []
    while len(out) < n:
        r = rng.random()
        if r < .36:
            a, op, b = one(rng, bad)
            v = res(a, op, b)
            conv = [("user", ask(rng, a, op, b)), ("assistant", show([line(a, op, b)], sentence(rng, a, op, b, v)))]
            if rng.random() < .4:
                if v.isdigit() and len(v) < 7 and rng.random() < .4:
                    o2, forms = rng.choice(MORE)
                    c = rng.randint(1, 12) if rng.random() < .7 else rng.randint(13, 200)
                    c = min(c, int(v)) if o2 == "-" else c
                    if c:
                        conv += [("user", rng.choice(forms).format(b=c)), ("assistant", show([line(v, o2, c)], sentence(rng, v, o2, c, res(v, o2, c))))]
                else:
                    a, op, b = one(rng, bad)
                    conv += [("user", rng.choice(NEXT).format(e=rng.choice(FORMS[op]).format(a=a, b=b))), ("assistant", show([line(a, op, b)], sentence(rng, a, op, b, res(a, op, b))))]
        elif r < .41:
            q, a = special(rng)
            conv = [("user", q), ("assistant", a)]
        elif r < .7:
            conv = story(rng)
        else:
            conv = steps(rng)
        if len(conv) == 2 and rng.random() < .13:
            conv = doubted(rng, conv)
        if rng.random() < .1:
            conv = list(rng.choice(INTRO)) + conv
        elif len(conv) == 2 and r >= .41 and rng.random() < .16:                # a story right after a sum: the old numbers do not matter
            a, op, b = one(rng, bad)
            conv = [("user", ask(rng, a, op, b)), ("assistant", show([line(a, op, b)], sentence(rng, a, op, b, res(a, op, b))))] + conv
        out.append(conv)
    return out
