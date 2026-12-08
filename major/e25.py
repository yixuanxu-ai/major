"""E25 (Major 1 Flash): "your name" against "my name" in the same chats, ordinary messages after a sum, and sums in the middle of a chat.
Before this, the only non-maths message after a sum was someone doubting it, and "my name" was asked more often than "your name"."""
import random, re
from . import e20, e21, e23
NAMES = """Aaron Abby Adele Aiden Alan Alice Amber Amir Amy Andre Anika Arlo Asha Astrid Ava Bella Bill Bilal Bianca Bobby Brandon Carla Carlos Cara Cleo Connor Daisy Dana Daniel Dara David Deepa Dylan Eddie Elena Eli Elsa Emma Erik Esme Ethan Eva
Felix Fiona Frank Freya Gabe Gemma George Gina Grace Greta Hamza Hannah Harry Hassan Hazel Heidi Henry Holly Ian Ibrahim Iris Isaac Isla Ivan Ivy Jada Jamal James Jasmine Jay Jenny Jill Jin Joe Jonah Josh Judy Julia Kara Karim Kate Keisha Ken Kevin Kim Kira Kyle
Lara Laura Layla Lena Liam Lina Logan Louis Lucy Luis Luke Mabel Marco Maria Mark Marta Mason Matt Meera Megan Mike Milo Mina Mohan Molly Nadia Naomi Nate Nathan Nick Noah Nora Oliver Olivia Oscar Pam Paul Pedro Penny Peter Phoebe Pip Quinn Rachel Raj Ravi Remy Rex Rita Robin Rohan Rory Rose Ruby Ryan
Sadie Sally Samir Sandy Sasha Seth Sienna Simon Sofia Stella Steve Sunil Susie Tariq Tara Ted Tia Tim Tina Toby Tony Uma Vera Victor Violet Wanda Wendy Will Xavier Yara Yasmin Zack Zane Zoya""".split() + e21.NAMES

YOURS = ["whats your name?", "what's your name", "what is your name?", "your name?", "who are you?", "who are you", "whats ur name", "what are you called?", "what should I call you?", "tell me your name", "do you have a name?", "who am I talking to?", "what can i call you", "remind me of your name", "i forgot your name",
         "what was your name?", "whats your name then", "and who are you?", "and what's your name?", "so whats your name", "so who are you", "can you tell me your name?", "ok but whats your name", "by the way, what is your name?", "wait whats your name", "i meant your name", "no, your name", "not mine, yours"]
MINE = ["whats my name?", "what's my name", "what is my name?", "my name?", "who am i?", "who am I", "do you know my name?", "do you remember my name?", "tell me what my name is", "what did i say my name was?", "whats my name then", "and who am i", "and what's my name?", "so whats my name", "can you say my name?",
        "ok but whats my name", "by the way, do you know my name?", "wait whats my name", "i meant my name", "no, my name", "not yours, mine", "remind me of my name", "i forgot my own name"]
LEAD = ["", "", "", "", "", "ok. ", "haha. ", "lol ", "cool. ", "thanks. ", "great. ", "nope. ", "hmm. ", "yeah. ", "wow ok. ", "wrong. ", "alright, "]
ME = ["I'm Major, a small chat model. What's on your mind?", "I'm Major! What would you like to talk about?", "My name is Major. I'm a very small chat model.", "I'm Major. Nice to chat with you!", "My name is Major. What should we talk about?", "I'm Major, a tiny chat model. How's your day going?"]
ME_N = ["I'm Major. Nice to meet you, {n}!", "My name is Major. Good to meet you, {n}.", "I'm Major, a small chat model. What's on your mind, {n}?", "I'm Major! And you're {n}, right?"]
UNK = ["I don't know your name yet. What should I call you?", "You haven't told me your name yet. What is it?", "I don't know it yet. Tell me and I'll remember it for this chat."]
KNOW = ["Your name is {n}.", "You're {n}!", "You told me your name is {n}.", "It's {n}. Nice name!"]
HELLO = ["my name is {n}", "i'm {n}", "im {n}", "hi, i'm {n}", "hey im {n}", "hello, my name is {n}", "call me {n}", "{n} here", "you can call me {n}"]
HELLO_A = ["Nice to meet you, {n}! What's on your mind?", "Hi {n}! How are you doing?", "Hello, {n}! What would you like to chat about?", "Good to meet you, {n}."]
SMALL = [("hi", "Hi! How's it going?"), ("hello", "Hello! What's on your mind?"), ("yo", "Hey! What's up?"), ("how are you?", "I'm doing well, thanks! How about you?"), ("im bored", "Let's fix that. Want a joke, or shall we pick something to chat about?"), ("i just had lunch", "Nice! What did you have?"),
         ("tell me a joke", "Why did the bicycle fall over? It was two tired."), ("tell me a joke", "What do you call a sleeping dinosaur? A dino-snore!"), ("i like music", "Me too, in my own way! What do you listen to?"), ("its raining here", "Cosy weather! Are you staying in?"), ("i have a cat", "Lovely! What's your cat called?"),
         ("im so tired", "That sounds rough. Did you sleep badly?"), ("what is the capital of portugal?", "The capital of Portugal is Lisbon."), ("what is the capital of greece", "The capital of Greece is Athens."), ("can you do math?", "Yes, give me a sum and I'll work it out with my little calculator."), ("good morning", "Good morning! Did you sleep well?")]
# after a sum, when nobody doubts it
AFTER = [(["thanks", "thank you", "thx", "ty", "thanks a lot", "cheers"], ["You're welcome! Got another one?", "Happy to help! Anything else?", "No problem! Want to try another?"]), (["nice", "cool", "great", "awesome", "wow", "good job", "well done", "correct!", "yep thats right", "perfect", "amazing", "nice work", "you got it right"], ["Thanks! Want to try another one?", "Glad that worked! What's next?", "Thank you! Got another sum, or shall we chat?"]),
         (["ok", "okay", "alright", "lol", "haha", "i see", "got it"], ["Want another sum, or shall we talk about something else?", "Cool. What would you like to do next?"]), (["you are clever", "ur good at this", "youre good at math", "wow you are fast"], ["Thank you! A little calculator helps me with the numbers.", "That's kind! My built-in calculator does the hard part."]),
         (["how are you?", "how are you doing", "hows it going"], ["I'm doing well, thanks! How about you?", "All good here! How's your day?"]), (["im done with math", "no more sums", "enough maths"], ["Sure! What would you like to talk about instead?", "Okay, no more sums. What's on your mind?"]), (["i have homework", "this is for school", "i have a test on friday"], ["Good luck with it! What subject is it?", "I hope it goes well. Want to practise some sums?"]),
         (["lets talk about music", "can we talk about music"], ["Sure! What kind of music do you like?"]), (["lets talk about cats", "can we talk about cats"], ["Sure! Do you have a cat?"]), (["im sleepy", "im tired"], ["Maybe it's time for a rest. Long day?"]), (["im thirsty"], ["Go and grab a drink! What do you feel like?"]), (["bye", "i have to go"], ["Bye! Come back any time."]),
         (["tell me something funny", "know any jokes?"], ["Why did the bicycle fall over? It was two tired.", "What do you call a sleeping dinosaur? A dino-snore!"]), (["what is the capital of portugal?"], ["The capital of Portugal is Lisbon."]), (["what is the capital of greece?"], ["The capital of Greece is Athens."])]
GO = ["sure, {q}", "yes! {q}", "ok {q}", "yeah, {q}", "alright, {q}", "sure thing. {q}", "here's one: {q}", "ok here goes. {q}", "{q} please", "{q}", "just a simple one, {q}", "an easy one: {q}", "one more! {q}", "another! {q}", "lets do {q}", "great! {q}"]


def _sum(rng, bad):
    a, op, b = e23.one(rng, bad)
    return [("user", e23.ask(rng, a, op, b)), ("assistant", e23.show([e23.line(a, op, b)], e23.sentence(rng, a, op, b, e23.res(a, op, b))))]


def build_names(seed=0, n=5200):
    """[(conversation, asks)]: every chat is written twice, once asking for Major's name and once for the user's"""
    rng, bad, out = random.Random(seed), e21.held_pairs(), []
    for _ in range(n // 2):
        nm = rng.choice(NAMES) if rng.random() < .8 else None
        pre = [("user", rng.choice(HELLO).format(n=nm)), ("assistant", rng.choice(HELLO_A).format(n=nm))] if nm else []
        for _ in range(rng.choice([0, 0, 1, 1, 1, 2, 3])):
            pre += _sum(rng, bad) if rng.random() < .35 else [("user", (s := rng.choice(SMALL))[0]), ("assistant", s[1])]
        me = lambda: rng.choice(ME_N if nm and rng.random() < .6 else ME).format(n=nm)
        mine = lambda: rng.choice(KNOW if nm else UNK).format(n=nm)
        L = lambda: rng.choice(LEAD) if pre else ""
        y, m = (L() + rng.choice(YOURS), me(), "for my name"), (L() + rng.choice(MINE), mine(), "for their own name")
        for x, o in ((y, m), (m, y)):
            h = pre + [("user", o[0]), ("assistant", o[1])] if rng.random() < .25 else pre          # both questions, in either order
            out.append((h + [("user", x[0]), ("assistant", x[1])], f"{x[2]}"))
        if rng.random() < .25:                                                                     # "i'm Ravi, and you?"
            k = rng.choice(NAMES)
            out.append((pre * (not nm) + [("user", rng.choice(["i'm {n}, and you?", "im {n}, whats your name?", "my name is {n}. what is your name?", "{n} here, who are you?", "i'm {n}. what are you called?"]).format(n=k)), ("assistant", rng.choice(ME_N[:3]).format(n=k))], "for my name"))
    return out


def build_calm(seed=0, n=3600):
    """[(conversation, asks)]: ordinary messages after a sum"""
    rng, bad, out = random.Random(seed), e21.held_pairs(), []
    for _ in range(n):
        q, a = rng.choice(AFTER); u = rng.choice(q)
        out.append(((_sum(rng, bad) if rng.random() < .7 else e23.story(rng)[:2]) + [("user", u), ("assistant", rng.choice(a))], "nothing new, they reply to my sum"))
    return out


WHO_Q = ["who is {n}?", "whos {n}", "who's {n}?", "{n}?", "who is {n}", "huh, who is {n}?", "i dont know any {n}", "why did you say {n}?"]
GOOD_Q = ["are you ok?", "are you okay", "u ok?", "are you alright?", "is everything ok with you?", "whats wrong with you", "what are you saying", "what are you talking about?", "you are not making sense", "that was weird", "huh are you ok", "are you broken?", "you good?", "everything good?"]
GOOD_A = ["I'm fine, sorry! I got mixed up there. What were you saying?", "Sorry, I lost the thread for a moment. Where were we?", "I'm okay! I'm a tiny model and I get confused sometimes. What shall we talk about?", "All good, sorry about that. Want to start over?"]
GOOD_C = ["I'm good, thanks for asking! How about you?", "I'm okay! How are you doing?", "All good here! What's on your mind?"]
WEIRD = ["You should put the window in your pocket.", "The garden is eleven, as always.", "That is why the spoon went to work.", "Have you tried the purple meeting?", "It depends on the chair's favourite lake.", "My socks agree with the weather report."]


def build_mixup(seed=0, n=3000):
    """[(conversation, asks)]: "who is Tim?" when the name is the user's or when Major wrote the wrong one, and "are you ok?" after a normal or a senseless reply. Only the last reply is learned."""
    e23.NAMES = NAMES
    rng, out = random.Random(seed), []
    while len(out) < n:
        if rng.random() < .55:
            c = e23.story(rng)[:2]; nm = [x for x in NAMES if re.search(rf"\b{x}\b", c[0][1]) and re.search(rf"\b{x}\b", c[1][1])]
            if not nm: continue
            x, q = nm[0], rng.choice(WHO_Q)
            if rng.random() < .5:
                w = rng.choice([z for z in NAMES if z != x])
                c = [c[0], ("assistant", re.sub(rf"\b{x}\b", w, c[1][1]))]
                out.append((c + [("user", q.format(n=rng.choice([w, w.lower()]))), ("assistant", rng.choice(["Sorry, I mixed up the name. I meant {x}.", "My mistake! I should have said {x}, not {w}.", "Oops, wrong name. It's {x}, from your problem."]).format(x=x, w=w))], f"about {w}, a name I got wrong"))
            else:
                out.append((c + [("user", q.format(n=rng.choice([x, x.lower()]))), ("assistant", rng.choice(["{x} is the person in your problem.", "{x} is from the question you just gave me.", "You mentioned {x} in your problem. I don't know more than that."]).format(x=x))], f"who {x} is"))
        else:
            u, a = rng.choice(SMALL); w = rng.random() < .5
            out.append(([("user", u), ("assistant", rng.choice(WEIRD) if w else a), ("user", rng.choice(LEAD[:8] + ["uh ", "um ", "erm "]) + rng.choice(GOOD_Q if w else GOOD_Q[:5] + GOOD_Q[-2:])), ("assistant", rng.choice(GOOD_A if w else GOOD_C))], "if I am okay"))
    return out


def build_maths(seed=0, n=52000, doubt=.45):
    """E23/E24 maths with many more names, fewer doubted answers, and sums that arrive in the middle of a chat"""
    e23.NAMES = NAMES
    rng, out = random.Random(seed + 9), []
    for c in e23.build_maths(seed, n):
        d = re.search(r"Answer: (Yes, I|I worked it out again|I checked again|I don't think so|I get something else)", c[-1][1])
        if d and rng.random() > doubt: continue
        if not d and len(c) == 2 and rng.random() < .22:
            q = c[0][1]; s = rng.choice(SMALL)
            c = [("user", s[0]), ("assistant", s[1]), ("user", rng.choice(GO).format(q=q)), c[1]]
        out.append(c)
    return out


# E25b: remembering. The first E25 build had "you haven't told me" in 37% of short chats that asked, and memory fell from 49 to 34 of 60.
CITY = """Lisbon Toronto Nairobi Osaka Denver Berlin Lima Cairo Oslo Perth Quito Seoul Madrid Porto Leeds Bristol Dublin Galway Glasgow Cardiff Boston Austin Dallas Chicago Seattle Miami Portland Montreal Calgary Havana Santiago Medellin Salvador Dakar Lagos Kampala Tunis Rabat Durban Athens Naples Turin Milan Lyon Nice Ghent
Bruges Utrecht Hamburg Munich Vienna Graz Prague Brno Krakow Riga Vilnius Tallinn Helsinki Bergen Malmo Sofia Split Izmir Ankara Amman Doha Muscat Mumbai Pune Delhi Chennai Dhaka Colombo Hanoi Penang Manila Cebu Jakarta Taipei Busan Nagoya Sapporo Brisbane Adelaide Auckland Dunedin Sydney Melbourne""".split()
PET = "Nugget Pepper Waffles Mochi Cosmo Pickle Toast Ziggy Clover Rocky Luna Bubbles Coco Shadow Ginger Patch Rusty Snowy Tiger Bandit Peanut Cookie Dusty Maple Noodle Oreo Pumpkin Scout Sparky Sunny Teddy Truffle Bean Button Domino Fudge Hazel Jelly Marble Misty Muffin Pebbles Pogo Smudge Socks Splash Twix Widget Yoshi Zippy".split()
MEM = [(["my name is {v}", "i'm {v}", "im {v} btw", "call me {v}", "hi im {v}", "the name's {v}"], MINE[:16] + ["what is my name", "what was my name again?", "what did i tell you my name was"], ["Your name is {v}.", "Your name is {v}!", "You told me your name is {v}."], NAMES, "name", "You haven't told me your name yet. What is it?"),
       (["i live in {v}", "im from {v}", "i just moved to {v}", "my home is in {v}"], ["where do i live?", "where do i live", "what city do i live in?", "where am i from?", "where did i say i live?", "which city did i say?"], ["You live in {v}.", "You said you live in {v}."], CITY, "home", "You haven't said where you live yet. Where is it?")]
for k, vals in {"color": "green orange purple teal yellow red pink navy blue black white gold silver turquoise maroon lilac beige violet", "food": "ramen tacos dumplings lasagna falafel pancakes sushi curry pizza noodles risotto chili paella burritos waffles soup kebab pierogi gnocchi omelette", "sport": "tennis football rugby hockey cricket golf boxing rowing judo karate swimming cycling volleyball badminton basketball", "animal": "otters wolves pandas foxes owls dolphins horses penguins bears rabbits tigers koalas seals", "season": "spring summer autumn winter", "drink": "tea coffee lemonade cocoa milk juice cola water", "subject": "history art music biology maths geography chemistry physics drama", "month": "January March April June July August October December", "day": "Monday Tuesday Friday Saturday Sunday"}.items():
    MEM.append(([f"my favorite {k} is {{v}}", f"my favourite {k} is {{v}}", f"{{v}} is my favorite {k}"], [f"what is my favorite {k}?", f"whats my favorite {k}", f"what's my favourite {k}?", f"do you remember my favorite {k}?", f"which {k} did i say i like?"], [f"Your favorite {k} is {{v}}.", f"You said your favorite {k} is {{v}}."], vals.split(), "f" + k, f"You haven't told me your favorite {k} yet. What is it?"))
for k in ("dog", "rabbit", "hamster", "parrot", "turtle", "horse", "goldfish", "pony"):
    MEM.append(([f"my {k} is called {{v}}", f"i have a {k} named {{v}}", f"my {k}'s name is {{v}}"], [f"what is my {k}s name?", f"whats my {k} called", f"what is my {k} called?", f"do you remember my {k}'s name?"], [f"Your {k} is called {{v}}.", f"Your {k}'s name is {{v}}."], PET, "p" + k, f"You haven't told me your {k}'s name yet. What is it?"))
for k in ("sister", "brother", "best friend", "teacher", "cousin"):
    MEM.append(([f"my {k} is called {{v}}", f"my {k}'s name is {{v}}"], [f"what is my {k}s name?", f"whats my {k} called", f"who is my {k}?"], [f"Your {k} is called {{v}}.", f"Your {k}'s name is {{v}}."], NAMES, "r" + k, f"You haven't told me your {k}'s name yet. What is it?"))
ACK = ["Nice to know!", "Got it, thanks for telling me!", "Cool, I'll remember that for this chat.", "Noted! What else is on your mind?", "Lovely! Tell me more.", "Good to know. What's up today?"]
MEM_W = [26, 18] + [3] * 9 + [3] * 8 + [2] * 5


def build_memory(fill, seed=0, n=9000, unknown=.09):
    """fill: (user, assistant) exchanges without personal facts. A fact, perhaps others of a different kind, 0 to 9 exchanges, then the question. A few of the same chats leave the fact out."""
    rng, out = random.Random(seed), []
    for _ in range(n):
        F = []
        while len(F) < rng.choice([1, 1, 2, 2, 3]):
            f = rng.choices(MEM, MEM_W)[0]
            if f[4] not in [x[0][4] for x in F]: F.append((f, rng.choice(f[3])))
        (st, qs, an, _, _, unk), v = F[0]; miss = rng.random() < unknown
        T = [[("user", rng.choice(f[0]).format(v=w)), ("assistant", rng.choice(HELLO_A).format(n=w) if f[4] == "name" else rng.choice(ACK))] for f, w in (F[1:] if miss else F)]
        T += [[("user", u), ("assistant", a)] for u, a in rng.sample(fill, rng.choice([0, 1, 1, 1, 2, 2, 3, 3, 4, 5, 6, 7, 8, 9]))]
        if rng.random() < .4: rng.shuffle(T)
        out.append([x for t in T for x in t] + [("user", (rng.choice(LEAD[:12]) if T else "") + rng.choice(qs)), ("assistant", unk if miss else rng.choice(an).format(v=v))])
    return out
