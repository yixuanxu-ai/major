"""Conversations that keep going (E18): a thread (a topic and the details the user adds) that the replies keep using.

Each bot reply (1) reacts to what the user just said, reusing their own words, and (2) asks one question about the thread, in a form that fits it.
User turns include the awkward real ones: short answers, "idk", "yeah", unfinished sentences ("uhm so you see..."), and topic switches.
Tests use entities and phrasings that never appear in the training lists (see TEST_*)."""
from __future__ import annotations

import random

# domain -> (entities, opening statements, questions [(qtype, text)])
D = {
    "food": (["chicken rice", "pizza", "ramen", "tacos", "sushi", "pasta", "dumplings", "curry", "burgers", "pancakes", "fried rice", "noodles", "salad", "pho", "waffles"],
             ["i like {e}", "i love {e}", "i had {e} today", "i want to eat {e}", "{e} is my favorite", "i just made {e}", "been craving {e} lately", "my favorite food is {e}"],
             [("why", "What do you like most about {e}?"), ("who", "Who do you usually eat {e} with?"), ("how", "Do you make {e} yourself, or get it from somewhere?"),
              ("often", "How often do you have {e}?"), ("fav", "Is there a place with great {e} near you?")]),
    "pets": (["my dog", "my cat", "my rabbit", "my hamster", "my parrot", "my turtle", "my goldfish"],
             ["i have {e}", "{e} is so funny", "i got {e} last year", "i was playing with {e}", "{e} is sleeping next to me", "i love {e}"],
             [("name", "What's {e}'s name?"), ("why", "What does {e} like to do most?"), ("how", "How did you end up with {e}?"), ("often", "How much time do you spend with {e}?")]),
    "hobby": (["chess", "guitar", "painting", "hiking", "swimming", "gardening", "baking", "drawing", "running", "reading", "photography", "cycling", "singing", "knitting", "skateboarding"],
              ["i like {e}", "i started {e} recently", "i've been doing {e} for years", "i want to get better at {e}", "i spent the weekend on {e}", "{e} is my hobby", "i love {e}"],
              [("why", "What got you into {e}?"), ("how", "How long have you been into {e}?"), ("hard", "What's the hardest part of {e} for you?"), ("often", "How often do you get to do {e}?")]),
    "place": (["japan", "paris", "the beach", "the mountains", "new york", "italy", "a small village", "iceland", "the countryside", "canada", "spain", "the lake"],
              ["i want to go to {e}", "i went to {e} last summer", "i love {e}", "i'm thinking about visiting {e}", "my dream is to visit {e}", "i just got back from {e}"],
              [("why", "What draws you to {e}?"), ("who", "Would you go to {e} alone, or with someone?"), ("what", "What would you want to do first in {e}?"), ("dream", "How do you picture a perfect day in {e}?")]),
    "media": (["sci fi movies", "jazz", "comedy shows", "horror movies", "pop music", "fantasy books", "anime", "documentaries", "rock music", "video games", "mystery novels", "podcasts"],
              ["i like {e}", "i've been into {e} lately", "i watched {e} all weekend", "i love {e}", "{e} are my favorite", "i can't stop with {e}"],
              [("why", "What do you like about {e}?"), ("fav", "Do you have a favorite one?"), ("who", "Do you enjoy {e} alone or with friends?"), ("often", "How much time do you spend on {e}?")]),
    "work": (["my job", "my homework", "my exam", "my project", "my class", "school", "my new job", "my presentation"],
             ["i'm stressed about {e}", "i have {e} tomorrow", "i've been working on {e}", "{e} is taking forever", "i finished {e}", "i'm bored with {e}"],
             [("what", "What part of {e} is the hardest?"), ("how", "How are you handling {e}?"), ("when", "When is it due?"), ("help", "Would a short break help with {e}?")]),
}
DETAIL = {   # user answers to each question type: {d} are details the bot can echo
    "why": ["it's just really good", "it makes me feel calm", "my mom introduced me to it", "it reminds me of my childhood", "it's so much fun", "i can't really explain it"],
    "who": ["with my family", "mostly by myself", "with my best friend", "with my sister", "with my coworkers"],
    "how": ["i learned from videos", "a friend showed me", "i just tried it one day", "it was a gift", "i found it by accident"],
    "often": ["almost every day", "once a week", "only on weekends", "not as much as i'd like", "every now and then"],
    "fav": ["yeah there's one downtown", "not really", "my uncle's place is the best", "i'm still looking"],
    "name": ["his name is Max", "her name is Luna", "she's called Bella", "his name is Charlie", "her name is Daisy"],
    "hard": ["finding the time", "staying patient", "getting started", "keeping it up", "the beginning"],
    "what": ["probably the food", "walking around everywhere", "just relaxing", "seeing the views", "meeting people"],
    "dream": ["walking around and eating", "relaxing by the water", "no plans, just exploring", "seeing everything slowly"],
    "when": ["friday", "next week", "in two days", "tomorrow morning"],
    "help": ["yeah maybe", "i guess so", "probably", "a walk would be nice"],
}
SHORT = ["yeah", "idk", "not sure", "maybe", "ok", "i guess", "hmm", "sort of", "kinda"]
UNFINISHED = ["uhm so you see...", "well...", "hmm so...", "so um...", "wait...", "i mean...", "so basically..."]
UNF_REPLY = ["Take your time. What were you going to say?", "No rush! Go on, I'm listening.", "Sure, take your time. What's on your mind?", "I'm listening. What were you about to say?"]
REACT = ["Nice, {e} sounds great!", "That's cool! {E} sounds like fun.", "Oh nice, {e}!", "I like that. {E} is a good thing to enjoy.", "Sounds good! {E} is a great one."]
REACT_D = ["{D} sounds nice.", "Got it, {d}. That makes sense.", "Ah, {d}. I like that.", "Okay, {d}. Good to know!", "That's good to hear: {d}."]
SHORT_REPLY = ["No worries! Let's look at it another way. {q}", "That's okay. {q}", "Fair enough. {q}", "All good. {q}"]
GENERIC_Q = {"food": "What's your favorite meal of the day?", "pets": "What's the funniest thing they do?", "hobby": "What would you like to learn next?", "place": "What would you pack first?",
             "media": "What's something you watched or heard recently?", "work": "What would make it easier?"}
SWITCH = ["anyway, let's talk about something else", "ok new topic", "different question", "can we talk about something else"]
SWITCH_REPLY = ["Sure! What would you like to talk about?", "Of course. Pick any topic you like.", "Okay! What's on your mind now?"]


def _cap(s):
    return s[0].upper() + s[1:]


def _ent(e):
    return e


def build(seed=0, n=3000, entities=None):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        dom = rng.choice(list(D))
        ents, opens, qs = D[dom]
        e = rng.choice(entities.get(dom, ents) if entities else ents)
        conv = [("user", rng.choice(opens).format(e=e)), ]
        qpool = qs[:]; rng.shuffle(qpool)
        qt, q = qpool.pop()
        conv.append(("assistant", rng.choice(REACT).format(e=e, E=_cap(e)) + " " + q.format(e=e, E=_cap(e))))
        for _turn in range(rng.randint(1, 3)):
            r = rng.random()
            if r < 0.18:                                                         # short / unsure answer: carry on from another angle
                conv.append(("user", rng.choice(SHORT)))
                qt, q = qpool.pop() if qpool else ("gen", GENERIC_Q[dom])
                conv.append(("assistant", rng.choice(SHORT_REPLY).format(q=q.format(e=e, E=_cap(e)))))
            elif r < 0.30:                                                       # unfinished sentence, then the real content
                conv.append(("user", rng.choice(UNFINISHED)))
                conv.append(("assistant", rng.choice(UNF_REPLY)))
                d = rng.choice(DETAIL.get(qt, DETAIL["why"]))
                conv.append(("user", d))
                qt, q = qpool.pop() if qpool else ("gen", GENERIC_Q[dom])
                conv.append(("assistant", rng.choice(REACT_D).format(d=d, D=_cap(d)) + " " + q.format(e=e, E=_cap(e))))
            else:                                                                # a real detail: echo it, ask the next question
                d = rng.choice(DETAIL.get(qt, DETAIL["why"]))
                conv.append(("user", d))
                qt, q = qpool.pop() if qpool else ("gen", GENERIC_Q[dom])
                conv.append(("assistant", rng.choice(REACT_D).format(d=d, D=_cap(d)) + " " + q.format(e=e, E=_cap(e))))
        if rng.random() < 0.15:
            conv += [("user", rng.choice(SWITCH)), ("assistant", rng.choice(SWITCH_REPLY))]
        out.append(conv)
    return out


# ---- held-out test: entities and openers that the generator never uses
TEST_ENT = {"food": ["laksa", "lasagna", "kimchi"], "pets": ["my ferret", "my horse"], "hobby": ["archery", "pottery", "surfing"], "place": ["norway", "the desert", "greece"],
            "media": ["opera", "board game videos", "poetry"], "work": ["my thesis", "my interview"]}
TEST_OPEN = ["been thinking about {e} a lot", "so {e} is basically all i talk about", "{e} has been on my mind", "honestly {e} is great"]
