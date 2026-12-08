#!/usr/bin/env python3
"""E20 tests. python tools/make_e20_tests.py -> evals/e20_test.{txt,json}, e20_never.json (facts never trained), e20_words.json (words only the tests use)."""
import json, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from major import e20
ROOT, rng, T = e20.ROOT, random.Random(20), []
if os.path.exists(f"{ROOT}/evals/e20_never.json"): os.remove(f"{ROOT}/evals/e20_never.json")
F = e20.facts(); by = lambda k: [f for f in F if f["kind"] == k]
minor = [f for f in by("cap") if f["w"] < 1]
never = rng.sample(minor, 20) + [f for f in F if f["id"] in ("qa:how many squares are on a chessboard", "qa:what is a group of fish called", "qa:who wrote charlotte's web", "qa:where is mount fuji", "qa:who discovered penicillin", "qa:how many keys does a piano have",
         "qa:what is the plural of tooth", "qa:when did the titanic sink", "qa:what do caterpillars turn into", "qa:what is the chemical symbol for silver", "who:Frida Kahlo", "who:Galileo Galilei", "who:Amelia Earhart", "who:Claude Monet", "who:Dr. Seuss",
         "def:a trumpet", "def:a compass", "def:a camel", "def:Uranus", "def:a hurricane", "def:a submarine", "def:Stonehenge", "def:Hanukkah", "def:a glacier", "def:a haiku")]
ids = {f["id"] for f in never} | {"rev:" + f["key"] for f in never if f["kind"] == "cap"} | {"cont:" + f["id"][4:] for f in never if f["kind"] == "cap"}
add = lambda cat, turns, **m: T.append((turns, {"cat": cat, **m}))
for k, n in (("def", 60), ("who", 30), ("qa", 60), ("cap", 60), ("cont", 15)):
    pool = [f for f in by(k) if f["id"] not in ids]
    for f in rng.sample(pool, n): add("fact_" + k, [rng.choice(f["held"])], kind=k, key=f["key"])
for f in never: add("fact_never", [rng.choice(f["q"])], kind=f["kind"], key=f["key"])
ENT = {"kite flying": "kite", "sourdough": "sourdough", "salsa dancing": "salsa", "beekeeping": "beekeeping", "my iguana": "iguana", "kimbap": "kimbap", "calligraphy": "calligraphy", "rollerblading": "rollerblading", "my dissertation": "dissertation",
       "zanzibar": "zanzibar", "birdwatching": "birdwatching", "falafel wraps": "wraps", "woodcarving": "woodcarving", "kayaking trips": "kayaking", "my tortoise": "tortoise", "ukulele": "ukulele"}
OPEN = ["lately it's all {e} for me", "can't get enough of {e} these days", "guess what, {e} again this weekend"]
SHORT = ["eh, hard to say", "mm could be", "sorta i guess", "dunno honestly"]
DET = ["my grandpa got me hooked", "it clears my head after work", "three times this month already", "there's a spot near the station", "i picked it up during lockdown", "the early mornings are the tough bit"]
UNF = ["okay so, picture this...", "right, so the other day...", "ugh where do i start...", "thing is, i kinda..."]
for e, w in ENT.items():
    for k in range(2):
        a, b = rng.sample(DET, 2); add("convo", [rng.choice(OPEN).format(e=e), rng.choice(SHORT), a, rng.choice(UNF), b], entity=w, d1=a, d2=b)
for n, j in [("Bogdan", "beekeeper"), ("Saoirse", "welder"), ("Tunde", "optician"), ("Ximena", "locksmith"), ("Anders", "lifeguard"), ("Keiko", "florist")]: add("intro", [f"hello, {n} here, i earn my living as a {j}"], name=n, job=j)
for q in e20.HELD_MADE + ["what's the name of the one who made you?", "yo who cooked you up"]: add("creator", [q])
add("creator", ["hi", "btw which lab built you"]); add("creator", ["what's the weather like on mars?", "ok, and who do i thank for making you?"])
for q in e20.HELD_PICK + ["hmm, i'll let YOU decide the subject", "got a subject in mind for us?"]: add("pick", ["hey", q])
for q in e20.HELD_LIKE + ["how do YOU spend your days?"]: add("like", [q])
for q in ["ytkjfhzfhnglu", "qwopzxmnre", "fjgkdlsaeu", "brtzkapoqx", "xzugvhqlme", "ploknjbhvgw"]: add("junk", ["hey", q])
for q in ["extraordinary", "bookkeeping", "Christchurch", "nightshift", "supercalifragilisticexpialidocious", "rhythm"]: add("not_junk", ["hey", q])
add("owner", ["Yooooo", "what do YOU want to chat about?"]); add("owner", ["if 2 + 2 = 4, and 4 + 4 = 8, what is 8 + 8? explain briefly."])
open(f"{ROOT}/evals/e20_test.txt", "w").write("\n".join("||".join(t) for t, _ in T) + "\n"); json.dump([m for _, m in T], open(f"{ROOT}/evals/e20_test.json", "w")); json.dump(sorted(ids), open(f"{ROOT}/evals/e20_never.json", "w"))
json.dump(sorted((set(ENT.values()) - {"wraps"}) | {"bogdan", "saoirse", "tunde", "ximena", "keiko"}), open(f"{ROOT}/evals/e20_words.json", "w")); print(len(T), "tests;", len(ids), "facts never trained")
