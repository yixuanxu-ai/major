#!/usr/bin/env python3
"""Held-out continuation test (E18). Entities, jobs and names here never appear in the training lists. python tools/make_convo_tests.py
Writes evals/convo_test.txt (user turns joined by ||) and evals/convo_test.json (per chat: the checks for each reply)."""
import json, os, random
from major.convo import TEST_ENT, TEST_OPEN
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rng = random.Random(11)
DETAILS = ["it just feels relaxing to me", "my cousin got me into it", "mostly on weekends", "i read about it online", "it makes my day better", "my neighbor does it too"]
SHORT = ["idk", "yeah", "maybe", "kinda", "not sure"]
UNF = ["uhm so you see...", "well...", "hmm so..."]
CHATS, META = [], []
for dom, ents in TEST_ENT.items():
    for e in ents:
        for k in range(2):
            opener = rng.choice(TEST_OPEN).format(e=e) if k else f"i really like {e}"
            d1, d2 = rng.sample(DETAILS, 2)
            turns = [opener, rng.choice(SHORT), d1, rng.choice(UNF), d2]
            CHATS.append(turns)
            META.append({"kind": "thread", "entity": e.replace("my ", ""), "d1": d1, "d2": d2})
INTRO = [("Sam", "nurse"), ("Priya", "firefighter"), ("Tomas", "farmer"), ("Aiko", "pilot"), ("Lena", "dentist"), ("Omar", "sailor"), ("Nina", "plumber"), ("Ravi", "chef")]
for name, job in INTRO:
    CHATS.append([f"hi i'm {name}, i work as a {job}", "it's a long day today", "thanks"])
    META.append({"kind": "intro", "name": name, "job": job})
FOLLOW = [("i want to know about volcanoes", "can you teach me more about it?", "volcano"), ("tell me about owls", "what else about them?", "owl"), ("i like kayaking", "how do i start with it?", "kayak"),
          ("lets talk about bridges", "why is that interesting?", "bridge"), ("i'm into stargazing", "any tips for it?", "star")]
for a, b, w in FOLLOW:
    CHATS.append([a, b]); META.append({"kind": "follow", "word": w})
open(f"{ROOT}/evals/convo_test.txt", "w").write("\n".join("||".join(c) for c in CHATS) + "\n")
json.dump(META, open(f"{ROOT}/evals/convo_test.json", "w"))
print(len(CHATS), "chats")
