"""Light reasoning examples for `major` (programmatic, correct by construction).

A visible one-or-two-sentence working-out before the answer ("3 + 4 = 7. So you
have 7 apples."), for the kinds of question where a small model benefits from
saying the step: small sums and differences, counting legs/items, calendar and
clock steps, comparisons, simple unit conversion, change from a purchase, and
one-step logic. Every answer is computed, so the data cannot teach wrong
arithmetic. Steps stay short because each generated token costs ~0.5 s on the
ESP32.

Decontamination: build() output is filtered with major.synth.contaminated against
evals/prompts_100.txt by the caller (tools/make_reasoning_data.py).
"""
from __future__ import annotations

import random
import re

ITEMS = ["apples", "books", "pencils", "marbles", "stickers", "cookies", "coins", "cards", "balloons",
         "shells", "stamps", "oranges", "toy cars", "flowers", "eggs", "candies"]
NAMES = ["Sam", "Maya", "Leo", "Priya", "Tom", "Ana", "Ben", "Zoe", "Omar", "Lily", "Jack", "Nora"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
LEGS = [("dog", 4), ("bird", 2), ("chicken", 2), ("horse", 4), ("cow", 4), ("person", 2),
        ("duck", 2), ("table", 4), ("chair", 4), ("insect", 6), ("octopus", 8)]
HEAVY = [("a rock", "a feather"), ("an elephant", "a mouse"), ("a car", "a bicycle"), ("a bucket of sand", "a bucket of air"),
         ("a brick", "a sponge"), ("a whale", "a fish"), ("a book", "a sheet of paper")]
UNITS = [("hour", "minutes", 60), ("minute", "seconds", 60), ("day", "hours", 24), ("week", "days", 7),
         ("year", "months", 12), ("meter", "centimeters", 100), ("kilometer", "meters", 1000),
         ("dollar", "cents", 100)]
SYLLOGISM = [("cats", "Tom", "a cat", "an animal"), ("birds", "Tweety", "a bird", "an animal"),
             ("roses", "this flower", "a rose", "a plant"), ("apples", "this fruit", "an apple", "a fruit"),
             ("dogs", "Rex", "a dog", "a mammal"), ("oaks", "this tree", "an oak", "a tree")]



def add(rng):
    a, b = rng.randint(2, 19), rng.randint(2, 19)
    item, name = rng.choice(ITEMS), rng.choice(NAMES)
    q = rng.choice([f"{name} has {a} {item} and gets {b} more. How many {item} does {name} have now?",
                    f"I have {a} {item}. My friend gives me {b} more. How many do I have?",
                    f"There are {a} {item} in a box and {b} in a bag. How many {item} are there in total?",
                    f"If I have {a} {item} and find {b} more, how many {item} do I have?"])
    s = rng.choice([f"You add them: {a} + {b} = {a + b}. So there are {a + b} {item}.",
                    f"Let me work it out: {a} + {b} = {a + b}. The answer is {a + b} {item}.",
                    f"Together that is {a} + {b} = {a + b}, so {a + b} {item}."])
    return q, s


def sub(rng):
    a = rng.randint(6, 30)
    b = rng.randint(2, a - 1)
    item, name = rng.choice(ITEMS), rng.choice(NAMES)
    q = rng.choice([f"{name} has {a} {item} and gives away {b}. How many are left?",
                    f"I had {a} {item} and lost {b}. How many {item} do I have left?",
                    f"There were {a} {item}. {b} were taken. How many {item} remain?"])
    s = rng.choice([f"Take away {b} from {a}: {a} - {b} = {a - b}. So {a - b} {item} are left.",
                    f"Let me work it out: {a} - {b} = {a - b}. That leaves {a - b} {item}."])
    return q, s


def mult(rng):
    a, b = rng.randint(2, 9), rng.randint(2, 9)
    item = rng.choice(ITEMS)
    q = rng.choice([f"There are {a} bags with {b} {item} in each. How many {item} are there altogether?",
                    f"If each box holds {b} {item} and I have {a} boxes, how many {item} is that?",
                    f"What is {a} times {b}?"])
    if q.startswith("What is"):
        s = f"{a} times {b} means {b} added {a} times, which is {a * b}. The answer is {a * b}."
    else:
        s = f"Each of the {a} groups has {b}, so {a} x {b} = {a * b}. That is {a * b} {item}."
    return q, s


def legs(rng):
    animal, k = rng.choice(LEGS)
    n = rng.randint(2, 9)
    q = rng.choice([f"How many legs do {n} {animal}s have in total?",
                    f"If there are {n} {animal}s, how many legs are there altogether?"])
    s = f"One {animal} has {k} legs, so {n} {animal}s have {n} x {k} = {n * k} legs."
    return q, s


def calendar_days(rng):
    i, k = rng.randrange(7), rng.randint(1, 10)
    q = rng.choice([f"If today is {DAYS[i]}, what day will it be in {k} days?",
                    f"It is {DAYS[i]} today. What day is it {k} days from now?"])
    j = (i + k) % 7
    s = f"Counting {k} days after {DAYS[i]}: that moves {k % 7} steps past a full week, so it will be {DAYS[j]}." if k > 7 else \
        f"Counting {k} days forward from {DAYS[i]} gives {DAYS[j]}."
    return q, s


def next_in_list(rng):
    if rng.random() < 0.5:
        i = rng.randrange(7)
        return rng.choice([f"What day comes after {DAYS[i]}?", f"Which day follows {DAYS[i]}?"]), \
            f"The days go in order, and after {DAYS[i]} comes {DAYS[(i + 1) % 7]}."
    i = rng.randrange(12)
    return rng.choice([f"What month comes after {MONTHS[i]}?", f"Which month follows {MONTHS[i]}?"]), \
        f"The months go in order, and after {MONTHS[i]} comes {MONTHS[(i + 1) % 12]}."


def compare_numbers(rng):
    a, b = rng.sample(range(2, 100), 2)
    q = rng.choice([f"Which is bigger, {a} or {b}?", f"Is {a} greater than {b}?"])
    if q.startswith("Which"):
        s = f"Compare them: {max(a, b)} is more than {min(a, b)}. So {max(a, b)} is bigger."
    else:
        s = (f"Compare them: {a} is more than {b}, so yes." if a > b
             else f"Compare them: {a} is less than {b}, so no.")
    return q, s


def heavier(rng):
    x, y = rng.choice(HEAVY)
    if rng.random() < 0.5:
        x, y = y, x
    heavy, light = (x, y) if (x, y) in HEAVY else (y, x)
    q = f"Which is heavier, {x} or {y}?"
    s = f"Think about it: {heavy} is much bigger than {light}. So {heavy} is heavier."
    return q, s


def units(rng):
    big, small, k = rng.choice(UNITS)
    n = rng.randint(2, 9)
    q = rng.choice([f"How many {small} are in {n} {big}s?", f"How many {small} are there in {n} {big}s?"])
    s = f"One {big} is {k} {small}, so {n} {big}s is {n} x {k} = {n * k} {small}."
    return q, s


def change(rng):
    price = rng.randint(1, 9)
    paid = rng.choice([10, 20]) if price < 10 else 20
    q = rng.choice([f"I buy a snack for ${price} and pay with ${paid}. How much change do I get?",
                    f"A toy costs ${price}. I give the shop ${paid}. What is my change?"])
    s = f"The change is what is left: {paid} - {price} = {paid - price}. So you get ${paid - price} back."
    return q, s


def syllogism(rng):
    plural, who, kind, cat = rng.choice(SYLLOGISM)
    q = rng.choice([f"All {plural} are {cat.split(' ', 1)[1]}s. {who} is {kind}. Is {who} {cat}?",
                    f"Every {kind.split(' ', 1)[1]} is {cat}. {who} is {kind}. Is {who} {cat}?"])
    s = f"Yes. {who} is {kind}, and every {kind.split(' ', 1)[1]} is {cat}, so {who} is {cat}."
    return q, s


def half_double(rng):
    n = rng.randint(2, 40) * 2
    if rng.random() < 0.5:
        return f"What is half of {n}?", f"Half means dividing by 2: {n} / 2 = {n // 2}. So half of {n} is {n // 2}."
    return f"What is double {n // 2}?", f"Double means times 2: {n // 2} x 2 = {n}. So double {n // 2} is {n}."


def even_odd(rng):
    n = rng.randint(2, 99)
    q = rng.choice([f"Is {n} even or odd?", f"Is the number {n} odd?"])
    parity = "even" if n % 2 == 0 else "odd"
    s = f"Look at the last digit: {n % 10}. A number ending in {n % 10} is {parity}. So {n} is {parity}."
    if q.endswith("odd?") and q.startswith("Is the"):
        s = f"Look at the last digit: {n % 10}. {n} is {parity}, so " + ("yes." if parity == "odd" else "no.")
    return q, s


def marked(q, s):
    """Split a worked reply into 'Thinking: <working> Answer: <result>' so the apps can show the reasoning separately.
    A one-sentence reply (a plain fact) is left as it is."""
    if s.startswith("Yes. ") or s.startswith("No. "):
        head, rest = s.split(". ", 1)
        return q, f"Thinking: {rest.rstrip('.')}. Answer: {head}."
    parts = re.split(r"(?<=[.!?])\s+", s.strip())
    if len(parts) < 2:
        if ", so " in s:                      # one-sentence worked fact: "<reason>, so <result>."
            r, res = s.split(", so ", 1)
            return q, f"Thinking: {r}. Answer: {res[0].upper()}{res[1:]}"
        return q, s
    think, ans = " ".join(parts[:-1]), parts[-1]
    think = re.sub(r"^(Let me work it out|You add them)\s*:\s*", "", think)
    ans = re.sub(r"^(So|The answer is|That is|That leaves)\s+", "", ans)
    return q, f"Thinking: {think} Answer: {ans[0].upper()}{ans[1:]}"


GENS = [add, add, sub, sub, mult, legs, calendar_days, next_in_list, compare_numbers, heavier, units,
        change, syllogism, half_double, even_odd]


def build(n: int = 3500, seed: int = 0):
    """n single-turn conversations as [(role, text), ...]; ~10% two-step follow-ups."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        q, s = marked(*rng.choice(GENS)(rng))
        conv = [("user", q), ("assistant", s)]
        if rng.random() < 0.1:
            q2, s2 = marked(*rng.choice(GENS)(rng))
            conv += [("user", rng.choice(["", "ok, ", "now ", "and "]) + q2[0].lower() + q2[1:]),
                     ("assistant", s2)]
        out.append(conv)
    return out
