#!/usr/bin/env python3
"""Automatic tests with checkable answers (seeds and values differ from the training generators).
  evals/reasoning_test.txt + .json : tiny sums / two-digit sums / differences / products / word problems; pass = the number after "Answer:" (or the last number) is right
  evals/longrecall_test.txt + .json: a fact, then N unrelated questions, then the question about the fact; pass = the reply contains the value
"""
import json, os, random
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rng = random.Random(777)
R, A = [], []
for _ in range(40):
    a, b = rng.randint(0, 12), rng.randint(0, 12); R.append(f"what is {a} + {b}"); A.append(a + b)
for _ in range(20):
    a, b = rng.randint(0, 12), rng.randint(0, 12); R.append(f"{a} times {b}"); A.append(a * b)
for _ in range(20):
    a, b = rng.randint(13, 99), rng.randint(13, 99); R.append(f"whats {a} + {b}"); A.append(a + b)
for _ in range(20):
    a = rng.randint(40, 300); b = rng.randint(12, 39); R.append(f"{a} minus {b}"); A.append(a - b)
for _ in range(10):
    a, b = rng.randint(11, 40), rng.randint(2, 9); R.append(f"what is {a} x {b}"); A.append(a * b)
for _ in range(20):
    n, a, b = rng.choice(["Rosa", "Kim", "Aidan", "Mei"]), rng.randint(3, 25), rng.randint(2, 15)
    if rng.random() < .5: R.append(f"{n} has {a} stickers and finds {b} more. how many now?"); A.append(a + b)
    else: R.append(f"{n} had {a + b} grapes and ate {b}. how many are left?"); A.append(a)
open(f"{ROOT}/evals/reasoning_test.txt", "w").write("\n".join(R) + "\n"); json.dump(A, open(f"{ROOT}/evals/reasoning_test.json", "w"))

FACT = [("my name is {v}", "what is my name?", ["Orla", "Bashir", "Yuki", "Mateo", "Tessa", "Nikolai"]),
        ("i live in {v}", "where do i live?", ["Gdansk", "Accra", "Hobart", "Bogota", "Tallinn", "Kyoto"]),
        ("my cat is called {v}", "what is my cats name?", ["Biscuit", "Mango", "Pixel", "Juno", "Bean", "Olive"]),
        ("my favorite fruit is {v}", "what is my favorite fruit?", ["mango", "cherry", "papaya", "plum", "lychee", "apricot"])]
FILL = ["tell me a joke", "whats the capital of france", "give me a tip for sleeping", "how many legs does a spider have", "say something nice", "what is a rainbow",
        "write a one line poem about rain", "what do cows eat", "give me a fun fact", "how do i boil an egg", "what color is the sky", "what is the biggest ocean"]
P, ANS = [], []
for n in (1, 3, 5, 7, 9):
    for _ in range(12):
        st, q, vals = rng.choice(FACT); v = rng.choice(vals)
        turns = [st.format(v=v)] + rng.sample(FILL, n) + [q]
        P.append("||".join(turns)); ANS.append({"n_fill": n, "value": v})
open(f"{ROOT}/evals/longrecall_test.txt", "w").write("\n".join(P) + "\n"); json.dump(ANS, open(f"{ROOT}/evals/longrecall_test.json", "w"))
print(len(R), "reasoning problems;", len(P), "long-recall prompts")
