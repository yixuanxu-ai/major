"""E20: facts from curated lists, who made Major, picking a topic, honest likes, emphasis in capitals, unreadable words.
Tests (tools/make_e20_tests.py) use wordings in HELD_* that never appear here, and tools/build_e20.py drops any example that repeats a test message."""
from __future__ import annotations

import json
import os
import random
import re

from .facts_text import DEFS, PEOPLE, QA

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
norm = lambda x: " ".join(re.sub(r"[^a-z0-9 ]", " ", x.lower()).split())
_rows = lambda s: [l.split("|") for l in s.strip().split("\n")]
cap = lambda s: s[0].upper() + s[1:]
PLURAL = {"the lungs", "bacteria", "the Olympics", "The Beatles"}
LIVING = {"J. K. Rowling", "Usain Bolt", "Michael Jordan"}

DEF_Q = ["what is {x}", "whats {x}", "what's {x}?", "tell me about {x}", "do you know what {x} is?", "explain {x}", "can you tell me about {x}", "what exactly is {x}", "describe {x}", "what do you know about {x}", "can you explain {x} to me", "{x}?"]
HELD_DEF = ["any idea what {x} is?", "my kid asked me what {x} is", "in simple words, what would you say {x} is?"]
WHO_Q = ["who is {x}", "who was {x}?", "whos {x}", "tell me about {x}", "what is {x} known for", "why is {x} famous?", "do you know who {x} is", "what did {x} do?"]
HELD_WHO = ["ever heard of {x}?", "i saw a movie about {x}, who was that?", "remind me who {x} was"]
CAP_Q = ["what is the capital of {c}", "whats the capital of {c}?", "capital of {c}?", "tell me the capital of {c}", "do you know the capital of {c}?", "which city is the capital of {c}", "{c} capital", "name the capital of {c}"]
HELD_CAP = ["if i fly to the capital of {c}, which city is that?", "geography quiz: {c}, capital?", "im trying to remember the capital city for {c}"]
REV_Q = ["which country has {k} as its capital?", "{k} is the capital of which country?", "what country is {k} the capital of"]
CONT_Q = ["what continent is {c} in", "which continent is {c} on?", "where is {c}", "where in the world is {c}?"]
HELD_CONT = ["{c} is part of which continent, do you know?"]
WRAP = ["{q}", "{q}?", "{q}", "{q}?", "hey {q}", "quick question, {q}", "can you tell me {q}", "do you know {q}?", "i have a question. {q}?", "so {q}"]
HELD_WRAP = ["trivia time: {q}", "settle a bet for me, {q}?", "random thought but {q}"]
ONE = [" answer in one word.", " one word only.", " short answer please.", " just the answer."]
MORE = ["", "", "", "", " Want to know more?", " What made you think of it?", " Are you learning about it?"]
THE = {"United States", "United Kingdom", "Netherlands", "Philippines", "United Arab Emirates", "Maldives", "Bahamas", "Gambia", "Czech Republic", "Dominican Republic", "Democratic Republic of the Congo", "Republic of the Congo",
       "Central African Republic", "Solomon Islands", "Marshall Islands"}
SKIP = {"Israel", "Palestine", "Kingdom of the Netherlands", "French Fifth Republic", "Kingdom of Denmark", "Sixth Republic of South Korea", "Vatican City", "Equatorial Guinea", "Nauru", "Yemen", "Bolivia", "Sri Lanka", "Eswatini", "South Africa",
        "Kerajaan Tulang Bawang", "Unyasa", "Serendip", "Federated States of Micronesia", "Saint Vincent and the Grenadines", "Tuvalu", "Palau", "Kiribati", "Saint Kitts and Nevis", "Antigua and Barbuda"}
ASCII = str.maketrans("áàâãäéèêëíîïóôõöúûüçñșțăøåÅʻ", "aaaaaeeeeiiioooouuucnstaoaA'")


def countries():
    """[(name with 'the' when needed, capital, continent or None)], best known first."""
    out = [("Norway", "Oslo", "Europe"), ("Denmark", "Copenhagen", "Europe")]
    for r in json.load(open(os.path.join(ROOT, "major", "countries.json"))):
        n, k, c = r["name"].translate(ASCII), r["capital"].translate(ASCII), r["continent"]
        n = {"People's Republic of China": "China", "The Gambia": "Gambia", "The Bahamas": "Bahamas"}.get(n, n)
        if r["name"] in SKIP or not k or "|" in k or not (n + k).isascii():
            continue
        c = None if n in ("Georgia", "Armenia", "Azerbaijan", "Cyprus") else {"Insular Oceania": "Oceania"}.get(c, c)
        out.append((("the " if n in THE else "") + n, k, c if c in ("Africa", "Asia", "Europe", "North America", "South America", "Oceania") else None))
    return out


def facts():
    """Every fact as {id, kind, q: [training questions], held: [test questions], a: full answer, short, check: regex, w: weight}."""
    F = []
    for x, d, extra in _rows(DEFS):
        be = "are" if x in PLURAL else "is"
        F.append(dict(id="def:" + x, kind="def", q=[q.format(x=x) for q in DEF_Q], held=[q.format(x=x) for q in HELD_DEF], a=f"{cap(x)} {be} {d}.", extra=extra, short=None, check=None, w=1.0, key=d))
    for x, d in _rows(PEOPLE):
        be = "were" if x in PLURAL else "is" if x in LIVING else "was"
        F.append(dict(id="who:" + x, kind="who", q=[q.format(x=x) for q in WHO_Q], held=[q.format(x=x) for q in HELD_WHO], a=f"{x} {be} {d}.", extra=None, short=None, check=None, w=1.3, key=d))
    for q, a, s in _rows(QA):
        qs = q.split(";")
        F.append(dict(id="qa:" + qs[0], kind="qa", q=qs, held=[h.format(q=qs[0]) for h in HELD_WRAP], a=a, extra=None, short=s, check=None, w=1.2, key=s))
    for i, (c, k, cont) in enumerate(countries()):
        w = 1.6 if i < 45 else 1.0 if i < 110 else 0.5
        F.append(dict(id="cap:" + c, kind="cap", q=[q.format(c=c) for q in CAP_Q], held=[q.format(c=c) for q in HELD_CAP], a=f"The capital of {c} is {k}.", extra=None, short=k, check=re.escape(k.lower()), w=w, key=k))
        if k != c:
            F.append(dict(id="rev:" + k, kind="rev", q=[q.format(k=k) for q in REV_Q], held=[], a=f"{k} is the capital of {c}.", extra=None, short=cap(c), check=None, w=w * .35, key=c))
        if cont and i < 130:
            F.append(dict(id="cont:" + c, kind="cont", q=[q.format(c=c) for q in CONT_Q], held=[q.format(c=c) for q in HELD_CONT], a=f"{cap(c)} is in {cont}.", extra=None, short=cont, check=cont.lower(), w=w * .5, key=cont))
    return F


def never_trained():
    """Facts kept out of training on purpose, to measure what the model invents. Little-known ones, so users lose nothing."""
    p = os.path.join(ROOT, "evals", "e20_never.json")
    return set(json.load(open(p))) if os.path.exists(p) else set()


REALLY = ["really?", "are you sure?", "wait really", "is that true?", "oh i didnt know that", "interesting", "cool, thanks"]


def build_facts(seed=0, n=26000, prefixes=()):
    rng, F = random.Random(seed), [f for f in facts() if f["id"] not in never_trained()]
    out, caps = [], [f for f in F if f["kind"] == "cap"]
    for f in rng.choices(F, weights=[f["w"] for f in F], k=n):
        q, r = rng.choice(f["q"]), rng.random()
        if f["kind"] == "qa":
            q = rng.choice(WRAP).format(q=q)
        if rng.random() < 0.5:
            q = q.lower()
        if f["short"] and r < 0.12:
            conv = [("user", q.rstrip("?") + "?" + rng.choice(ONE)), ("assistant", f["short"])]
        elif f["kind"] == "cap" and r < 0.17:
            wrong = rng.choice(caps)["short"]
            if wrong == f["short"]:
                continue
            c = f["id"][4:]
            conv = [("user", rng.choice(["isn't {w} the capital of {c}?", "is {w} the capital of {c}?", "{w} is the capital of {c} right?"]).format(w=wrong, c=c)), ("assistant", f"No, the capital of {c} is {f['short']}.")]
        else:
            a = f["a"]
            if f["extra"] and rng.random() < 0.55:
                a += " " + f["extra"]
            conv = [("user", q), ("assistant", a + rng.choice(MORE))]
            if rng.random() < 0.12:
                u = rng.choice(REALLY)
                conv += [("user", u), ("assistant", ("Yes. " + f["a"]) if "?" in u or "really" in u else rng.choice(["Glad you liked it! Want another fact?", "It's a fun one! Anything else you're curious about?", "You're welcome! What else would you like to know?"]))]
            elif f["extra"] and rng.random() < 0.12:
                conv[1] = ("assistant", f["a"])
                conv += [("user", rng.choice(["tell me more", "what else?", "anything else about it?", "go on"])), ("assistant", f["extra"])]
        if prefixes and rng.random() < 0.25:                                   # facts are also asked in the middle of a chat
            conv = list(rng.choice(prefixes)) + conv
        out.append(conv)
    return out


# ------------------------------------------------------------------ who made Major (the owner's wording: "theguywhosucks", also known as Yixuan)
MADE_Q = ["who made you?", "who created you?", "who built you?", "who trained you?", "who is your creator?", "whos your creator", "who's your maker?", "who are you made by", "who developed you?", "who designed you?", "who programmed you?",
          "who came up with you?", "who owns you?", "whos behind you", "who is your developer", "who wrote you?", "who do you belong to?", "what company made you?", "which company built you?", "so who made u"]
HELD_MADE = ["i wonder who put you together", "name the person that made you", "whose project are you?", "did someone make you? who?"]
MADE_A = ["I was made by theguywhosucks, also known as Yixuan.", "My creator is theguywhosucks, also known as Yixuan.", "theguywhosucks made me, also known as Yixuan.", "Yixuan made me. Online, that's theguywhosucks.",
          "I'm a project by theguywhosucks, also known as Yixuan."]
MADE_TAIL = ["", "", "", " I'm a small chat model that can run on a tiny chip.", " What would you like to know?"]
NOT_Q = ["did openai make you?", "are you made by google?", "were you made by openai", "are you chatgpt?", "did google build you", "are you from meta?", "is openai your creator?", "are you made by a big company?", "did microsoft make you"]
WHOIS_Q = ["who is theguywhosucks?", "whos theguywhosucks", "who is yixuan?", "whos yixuan", "do you know yixuan?", "do you know theguywhosucks?", "tell me about your creator", "what do you know about your creator?", "who is theguywhosucks really"]
WHOIS_A = ["That's my creator! theguywhosucks is also known as Yixuan.", "theguywhosucks, also known as Yixuan, is the person who made me.", "Yixuan is my creator, also known as theguywhosucks. I don't know much more than that."]
IAM_Q = ["i'm yixuan", "my name is yixuan", "hi, i'm yixuan", "im theguywhosucks", "i am theguywhosucks", "hey its yixuan", "i'm a researcher named yixuan"]
IAM_A = ["Nice to meet you, Yixuan! That's my creator's name too.", "Hi Yixuan! My creator has that name. Is it really you?", "Hello, Yixuan! If you're the one who made me, thank you!"]
IMADE_A = ["Really? My creator is theguywhosucks, also known as Yixuan. If that's you, thank you!", "Oh! Then you must be theguywhosucks, also known as Yixuan. Nice to meet you!"]


def build_creator(seed=0, n=2600):
    rng = random.Random(seed)
    hello = [("user", "hi"), ("assistant", "Hey! What's up?")]
    who = [("user", "who are you?"), ("assistant", "I'm Major, a small chat model.")]
    out = []
    for _ in range(n):
        r = rng.random()
        pre = rng.choice([[], [], hello, who])
        if r < 0.5:
            c = pre + [("user", rng.choice(MADE_Q)), ("assistant", rng.choice(MADE_A) + rng.choice(MADE_TAIL))]
            if rng.random() < 0.3:
                c += [("user", rng.choice(WHOIS_Q[:4] + ["who is that?", "whos that"])), ("assistant", rng.choice(WHOIS_A))]
        elif r < 0.68:
            c = pre + [("user", rng.choice(NOT_Q)), ("assistant", rng.choice(["No, ", "Nope! "]) + rng.choice(["I was made by theguywhosucks, also known as Yixuan.", "I'm Major. My creator is theguywhosucks, also known as Yixuan."]))]
        elif r < 0.86:
            c = pre + [("user", rng.choice(WHOIS_Q)), ("assistant", rng.choice(WHOIS_A))]
        elif r < 0.95:
            c = [("user", rng.choice(IAM_Q)), ("assistant", rng.choice(IAM_A))]
            if rng.random() < 0.4:
                c += [("user", "whats my name?"), ("assistant", "Your name is Yixuan." if "yixuan" in c[0][1] else "You said you're theguywhosucks.")]
        else:
            c = [("user", rng.choice(["i made you", "i created you", "i'm your creator", "i built you"])), ("assistant", rng.choice(IMADE_A))]
        out.append(c)
    return out


MADE_RX = re.compile(r"\bwho('?s| is| are)? ?(it that )?(made|created|built|trained|developed|designed|programmed) (you|u)\b|\byour (creator|maker|developer)\b", re.I)


def fix_creator(conv, rng):
    """Older data said 'I was trained as a small experiment'. The same question must have one answer everywhere."""
    out, user = [], ""
    for r, t in conv:
        if r == "user":
            user = t
        elif MADE_RX.search(user) and "yixuan" not in t.lower():
            t = rng.choice(MADE_A)
        out.append((r, t))
    return out


# ------------------------------------------------------------------ Major picks the topic; honest likes; food; chained sums; unreadable words
PICK_Q = ["what do you want to talk about?", "what do you wanna talk about", "what do you want to chat about?", "you pick a topic", "you choose", "idk, you choose", "idk you pick", "pick a topic for us", "you decide", "surprise me", "anything, you pick",
          "what should we talk about?", "give me a topic", "i dont know, what about you?", "whatever you want", "what topics do you like?", "you start", "choose something to talk about", "what would you like to chat about?"]
HELD_PICK = ["your call, what are we chatting about", "i'm out of ideas, take the lead", "lets discuss whatever is on YOUR mind"]
PICKS = [("space", "Would you ever want to visit the Moon?"), ("food", "What's the best thing you've eaten this week?"), ("animals", "If you could talk to one animal, which would it be?"), ("movies", "What's a movie you could watch again and again?"),
         ("music", "What song is stuck in your head lately?"), ("travel", "If you could go anywhere tomorrow, where would you go?"), ("dreams", "Do you remember any strange dreams?"), ("the ocean", "Did you know an octopus has three hearts?"),
         ("games", "What's a game you never get tired of?"), ("superpowers", "Would you rather fly or be invisible?"), ("the weather", "Do you like rainy days or sunny days more?"), ("hobbies", "Is there something new you'd like to learn?"),
         ("books", "What's a story you still think about?"), ("dinosaurs", "Which dinosaur do you think was the coolest?"), ("holidays", "What's your favorite day of the year?"), ("robots", "What job would you give a robot at home?"),
         ("childhood", "What did you love doing as a kid?"), ("art", "Do you like to draw or paint?"), ("sports", "Do you play anything, or just watch?"), ("volcanoes", "Did you know melted rock above the ground is called lava?")]
LIKE_Q = ["what do you like to do?", "what do you do for fun?", "do you have hobbies?", "whats your hobby", "what do you enjoy?", "what makes you happy?", "do you like anything?", "what do you like?", "what are you into?", "what do you do in your free time"]
HELD_LIKE = ["got any hobbies, major?", "what's fun for a thing like you?"]
LIKE_A = ["I like chatting, it's the one thing I do! What do you like to do?", "I'm a chat model, so talking with people is my whole day. What about you?", "No hobbies for me, I live on a chip. But I like hearing about yours. What do you do for fun?",
          "Just this! I chat with people. What's something you enjoy?"]
EAT_Q = ["what should i eat {w}?", "what should i have for {m}", "im hungry, any ideas?", "what can i cook {w}", "ideas for {m}?", "i dont know what to eat", "suggest something for {m}", "what should i make for {m}?", "im hungry"]
EAT_A = ["How about pasta with tomato sauce? It's quick and easy.", "Maybe fried rice with egg and vegetables. It's good for using up leftovers.", "How about a warm soup and some bread?", "You could make an omelette with cheese. It only takes a few minutes.",
         "Tacos could be fun. You can put almost anything in them.", "How about noodles with some vegetables?", "A sandwich and some fruit is easy and tasty.", "Maybe pancakes! They work at any time of day."]


def build_social(seed=0, n=3600):
    rng = random.Random(seed)
    hello = [[], [("user", "hi"), ("assistant", "Hi! What would you like to chat about?")], [("user", "yooo"), ("assistant", "Hey! What's up?")], [("user", "im bored"), ("assistant", "Let's fix that! What do you feel like talking about?")]]
    out = []
    for _ in range(n):
        r = rng.random()
        if r < 0.5:
            t, o = rng.choice(PICKS)
            a = rng.choice(["Let's talk about {t}! {o}", "How about {t}? {o}", "I pick {t}! {o}", "Okay, {t}. {o}"]).format(t=t, o=o)
            out.append(list(rng.choice(hello)) + [("user", rng.choice(PICK_Q)), ("assistant", a)])
        elif r < 0.75:
            out.append(list(rng.choice(hello)) + [("user", rng.choice(LIKE_Q)), ("assistant", rng.choice(LIKE_A))])
        else:
            q = rng.choice(EAT_Q).format(w=rng.choice(["today", "tonight", "now", "this evening"]), m=rng.choice(["dinner", "lunch", "breakfast", "a snack"]))
            out.append([("user", q), ("assistant", rng.choice(EAT_A))])
    return out


def build_chain(seed=0, n=700):
    """'if 2 + 2 = 4, and 3 + 3 = 6, what is 5 + 4?': only the last sum matters. Sums up to 20, as in the small-sum table."""
    rng, out = random.Random(seed), []
    for _ in range(n):
        a, b = rng.randint(1, 10), rng.randint(1, 10)
        if (a, b) == (8, 8):
            continue                                                           # the owner's example stays a test
        x, y = rng.randint(1, 9), rng.randint(1, 9)
        q = rng.choice(["if {x} + {y} = {z}, what is {a} + {b}?", "{x} + {y} is {z}. so what is {a} + {b}", "ok and {a} + {b}?", "what is {a} + {b}? explain briefly.", "whats {a} + {b}, keep it short"]).format(x=x, y=y, z=x + y, a=a, b=b)
        out.append([("user", q), ("assistant", f"Thinking: {a} + {b} = {a + b}. Answer: {a + b}.")])
    return out


JUNK_A = ["I couldn't read that one. Could you type it again?", "That doesn't look like a word I know. What did you mean?", "Looks like a typo! What did you want to say?", "Ha, your keyboard had fun there. What's up?"]


def build_junk(seed=0, n=1300):
    """Random letters that still contain vowels ('ytkjfhzfhnglu'). Real words and names are never generated: each has a run of 4+ consonants and an odd pair."""
    rng, out = random.Random(seed), []
    odd = re.compile(r"[bcdfghjklmnpqrstvwxz]{4,}")
    rare = re.compile(r"[jqxzvk][bcdfghjklmnpqrstvwxz]|[bcdfghjklmnpqrstvwxz][jqxz]")
    pre = [[], [], [("user", "hi"), ("assistant", "Hey! What's up?")], [("user", "hhhhhhhhhh"), ("assistant", "That's a lot of letters! What's up?")], [("user", "i like drawing"), ("assistant", "Drawing is fun. What do you like to draw?")]]
    while len(out) < n:
        w = "".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(rng.randint(6, 15)))
        if odd.search(w) and rare.search(w):
            out.append(list(rng.choice(pre)) + [("user", w if rng.random() < .85 else w + " " + w[::-1][:6]), ("assistant", rng.choice(JUNK_A))])
    return out


def emphasise(conv, rng, p=0.05):
    """Sometimes the user stresses one word: 'what do YOU think'."""
    out = []
    for r, t in conv:
        ws = t.split()
        if r == "user" and 3 <= len(ws) <= 16 and rng.random() < p:
            idx = [i for i, w in enumerate(ws) if w.isalpha() and w.islower() and 2 <= len(w) <= 7]
            if idx:
                pref = [i for i in idx if ws[i] in ("you", "so", "what", "really", "not", "best", "love", "hate", "now", "why", "never", "all")]
                i = rng.choice(pref or idx); ws[i] = ws[i].upper(); t = " ".join(ws)
        out.append((r, t))
    return out


# ------------------------------------------------------------------ the leak filter: no training example may contain a test message
_HELD = None


def held():
    """(exact test messages, words that only tests use). The 31 'never trained' facts of the E15 test are released on purpose: users should get them."""
    global _HELD
    if _HELD is None:
        E = lambda f: os.path.join(ROOT, "evals", f)
        ex = {norm(t) for f in ("battery_attractor.txt", "e20_test.txt", "e21_test.txt", "e22_test.txt", "e24_test.txt", "e25_test.txt", "e25b_test.txt", "prompts_100.txt", "prompts_v3.txt") for l in open(E(f)) if l.strip() and not l.startswith("#") for t in l.strip().split("||")}
        meta, prompts = json.load(open(E("king_test.json"))), [l.rstrip("\n") for l in open(E("king_test.txt"))]
        ex |= {norm(t) for p, m in zip(prompts, meta) if m["cat"] != "fact_heldout" for t in p.split("||")[-1:]}
        ex |= {norm(l.split("||")[0]) for l in open(E("longrecall_test.txt"))}                       # the facts users state; the questions are generic
        ex |= {norm(t) for l in open(E("convo_test.txt")) for t in l.strip().split("||") if len(t.split()) >= 4}
        from .think import GREETONLY, _collapse
        ex.discard("who made you")                                             # the first thing people ask about its maker
        _HELD = ({x for x in ex if x and not GREETONLY.match(_collapse(x))}, set(json.load(open(E("e20_words.json")))))
    return _HELD


def leaks(turns):
    """The message being answered is a test message, or any message uses a word that only the tests use. Plain greetings are never blocked."""
    ex, words = held()
    users = [norm(t) for r, t in turns if r == "user"]
    return users[-1] in ex or any(words & set(u.split()) for u in users)
