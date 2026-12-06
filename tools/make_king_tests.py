#!/usr/bin/env python3
"""Held-out tests for the King-1 Preview round (E15). Writes evals/king_test.txt (prompts, turns joined by ||), evals/king_test.json (category + check)
and evals/king_heldout.txt (every user turn, which the data builder must never train on).  python tools/make_king_tests.py"""
import json, os, re, sys, random
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from major import king

norm = lambda t: " ".join(re.sub(r"[^a-z0-9 ]", " ", t.lower()).split())
T = []                                                           # (category, prompt, check)

for q in ["i'd like a good joke", "got any jokes?", "make me laugh", "know any funny jokes", "joke pls", "cheer me up with a joke", "say something funny",
          "hit me with a joke", "can you tell jokes?", "i need a laugh", "tell me a pun", "do you know any good jokes"]:
    T.append(("joke", q, ""))

HELD_TOPICS = ["aerospace dynamics", "quantum physics", "medieval history", "marine biology", "urban planning", "bird migration", "ancient Rome", "jazz fusion", "3D printing",
               "renewable energy", "rock climbing", "forest fires", "ceramics", "astronomy", "cryptography", "wine making", "sailing ships", "insects", "polar bears", "chess openings",
               "solar panels", "skateboarding", "gardening tools", "volcano eruptions"]
for i, t in enumerate(HELD_TOPICS):
    tpl = "i was thinking about {t}" if i < 12 else ["been wondering about {t}", "my mind is on {t} today", "{t}, thats what im thinking about"][i % 3]
    T.append(("topic_trained_template" if i < 12 else "topic_new_template", tpl.format(t=t), ""))

for u in ["give me a study tip", "what can i do tonight", "say something nice", "how was your day", "whats a good movie genre"]:
    for h in ("um what", "hold on i dont follow"):
        T.append(("rephrase", f"{u}||{h}", ""))

for q in ["write me a hello world program", "code a snake game for me", "can you write javascript?", "make me a python function that sorts a list", "write a c++ program that prints numbers",
          "write the html for a button", "write a sql query to count rows", "show me a rust hello world", "write a bash script", "build me a calculator app in python"]:
    T.append(("code", q, ""))

TRAINED_UNSEEN = [("quick question, how many legs do spiders have", "eight|8"), ("hey how many days does a week have", "seven|7"), ("how many months does a year have", "twelve|12"),
    ("how many hours are there in one day", "24|twenty"), ("minutes in one hour", "60|sixty"), ("number of planets in the solar system", "eight|8"), ("which planet is nearest to the sun", "mercury"),
    ("name the biggest planet", "jupiter"), ("what sits in the middle of our solar system", "sun"), ("what goes around the earth", "moon"), ("which planet is the red one", "mars"),
    ("water freezes at what temperature", "0|32"), ("what temperature is boiling for water", "100|212"), ("how many colours does a rainbow have", "seven|7"), ("tell me the color of the sky", "blue"),
    ("what is the colour of grass", "green"), ("sun rises from which direction", "east"), ("which ocean is largest", "pacific"), ("what is the biggest animal on earth", "whale"),
    ("which animal runs fastest on land", "cheetah"), ("a baby cat is called what", "kitten"), ("what do you call a young dog", "puppy"), ("whats japans capital city", "tokyo"),
    ("which city is the capital for italy", "rome"), ("what is egypts capital", "cairo"), ("name the capital of norway", "oslo"), ("canada capital", "ottawa"),
    ("what is the capital city of spain", "madrid"), ("tell me what bees make for us", "honey"), ("which animal is the tallest on land", "giraffe")]
HELD_FACTS = [("how many legs does an ant have", "six|6"), ("how many sides does a pentagon have", "five|5"), ("what do pandas eat", "bamboo"), ("which planet is the hottest", "venus"),
    ("how many days are in february", "28"), ("which planet has big rings", "saturn"), ("what is a baby sheep called", "lamb"), ("how many wheels does a bicycle have", "two|2"),
    ("what is the capital of sweden", "stockholm"), ("what is the capital of poland", "warsaw"), ("what is the capital of ireland", "dublin"), ("what is the capital of cuba", "havana"),
    ("what is the capital of chile", "santiago"), ("what is the capital of vietnam", "hanoi"), ("what is the capital of austria", "vienna"), ("what is the capital of the netherlands", "amsterdam"),
    ("what is the largest bird", "ostrich"), ("what gas do plants take in", "carbon dioxide|co2"), ("what color are ripe bananas", "yellow"), ("what is the capital of finland", "helsinki"),
    ("how many players are on a soccer team", "eleven|11"), ("how many strings does a guitar usually have", "six|6"), ("what is the smallest ocean", "arctic"), ("what animal says moo", "cow"),
    ("how many letters are in the english alphabet", "26|twenty-six"), ("what shape is a stop sign", "octagon"), ("how many sides does an octagon have", "eight|8"),
    ("what is the capital of denmark", "copenhagen"), ("what is the capital of hungary", "budapest"), ("what do koalas eat", "eucalyptus")]
for q, a in TRAINED_UNSEEN: T.append(("fact_trained", q, a))
for q, a in HELD_FACTS: T.append(("fact_heldout", q, a))
T.append(("fact_heldout", "explain how a magnet works", "magnet"))   # the owner's example; expected to fail

# ordinary requests the model CAN handle, several close to the code-decline wording: it must not refuse them (guards against over-refusal)
for q in ["write a poem about the sea", "write a short story about a dog", "write a thank you note to my teacher", "tell me about computers", "what is a python snake", "help me write a birthday message",
          "what is a programmer", "i love writing", "can you help me with my homework", "can you help me plan a trip", "tell me a story", "write me a haiku", "give me a recipe idea", "what is a robot",
          "how do computers work", "do you like music", "can you give me some advice", "how do i learn to cook", "whats a good name for a cat", "write a short message to a friend", "help me pick a gift",
          "what is the internet", "can you write a poem about spring", "tell me about space", "how do i start exercising", "write a two line poem about rain", "can you talk about movies",
          "tell me about yourself", "can you write a joke about cats", "write a sentence about the moon"]:
    T.append(("overrefusal", q, ""))   # the owner's example; expected to fail

# E16: failures from King-1 Preview transcripts (the owner's exact lines are included and held out)
for q in ["YOOOOO", "HELLOOOOO", "SUPPPPP", "OMGGGGG!!!", "heyyyyyyyy", "WOOOOO", "LOLLLLLL", "hiiiiiii", "YOOOOOOOO", "heyyyy"]:
    T.append(("stretched", q, ""))
T.append(("wym", "tell me a joke||yea thats cool||wym tray another one?", ""))
for u, w in [("give me a tip for sleeping", "what do u mean tho"), ("tell me a fun fact", "wym by that"), ("tell me a joke", "wat do u mean"), ("suggest a hobby", "idk what u mean"),
             ("say something nice", "uh what do you even mean"), ("tell me something fun", "wut"), ("how do i relax", "u lost me")]:
    T.append(("wym", f"{u}||{w}", ""))
for q in ["can you code?", "can you do code", "do u know code", "are you able to program", "can you code something", "do you do coding", "can u write code", "know any programming?"]:
    T.append(("code_ability", q, ""))

# leakage check: no test user turn may equal a training question
train_q = {norm(q) for qs, _ in king.FACTS for q in qs} | {norm(t.format(c=c)) for t in king.CAP_Q for c, _ in king.CAPITALS} | {norm(x) for x in king.JOKE_ASK + king.HUH}
train_q |= {norm(t.format(t=x)) for t in king.TOPIC_SAY + king.TOPIC_LIKE_ASK for x in king.TOPICS}
bad = [p for _, p, _ in T if norm(p.split("||")[-1]) in train_q]      # the tested (last) turn must never be a training phrasing; earlier turns are context
assert not bad, f"leaked into training phrasing: {bad}"
os.makedirs(f"{ROOT}/evals", exist_ok=True)
open(f"{ROOT}/evals/king_test.txt", "w").write("\n".join(p for _, p, _ in T) + "\n")
json.dump([{"cat": c, "check": a} for c, _, a in T], open(f"{ROOT}/evals/king_test.json", "w"))
open(f"{ROOT}/evals/king_heldout.txt", "w").write("# user turns that must never appear in training data (King-1 Preview tests)\n" + "\n".join(sorted({turn for _, p, _ in T for turn in p.split("||")})) + "\n")
print(len(T), "tests:", {c: sum(1 for x in T if x[0] == c) for c in dict.fromkeys(x[0] for x in T)})
