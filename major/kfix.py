"""Fixes for failures found in King-1 Preview transcripts (E16).

  stretched   "YOOOOO" -> "Hmm, the end of that message got scrambled": the keyboard-mash repair fired on a stretched, all-caps greeting.
              Contrast data: stretched / shouted greetings and reactions get ordinary friendly replies.
  wym         "wym tray another one?" -> nonsense. Short confused follow-ups ("wym", "wut", "what do u mean") after an offer get a clarification of the
              offer; after any other reply they get a polite "ask me again".
  code        "can you code?" -> an unrelated ESP32 reply. Questions about coding ability get the plain decline (the write-code requests are in chatfix).

Held out for the tests (never generated): see tools/make_king_tests.py (category stretched / wym / code_ability)."""
from __future__ import annotations

import random

from .chatfix import CODE_A

GREETS = ["yo", "hey", "hi", "hello", "sup", "hola", "heyy", "howdy", "yoo", "hiya", "ayo", "oi"]
REACT = ["lol", "omg", "wow", "haha", "yay", "bruh", "nice", "cool", "yes", "wooo", "ooh", "aww"]
GREET_REPLY = ["Hey! What's up?", "Hey there! How's it going?", "Hi! What's on your mind?", "Hey! Good to hear from you. What are you up to?", "Hello! How are you doing?",
               "Hey! What would you like to chat about?"]
REACT_REPLY = ["Ha! What happened?", "Right? Tell me more.", "Nice! What's got you excited?", "Ha, I like the energy. What's up?", "Wow! What's going on?", "Ha! Go on, I'm listening."]


def _stretch(rng, w):
    """yo -> yooooo, hey -> heyyyy, lol -> lolll, OMG -> OMGGGG (the last letter repeated 3-8 times, optionally shouted and with !!!)."""
    out = w + w[-1] * rng.randint(3, 8)
    if rng.random() < 0.5:
        out = out.upper()
    if rng.random() < 0.25:
        out += "!" * rng.randint(1, 3)
    return out


def stretched(rng, n):
    out = []
    for _ in range(n):
        if rng.random() < 0.55:
            w = rng.choice(GREETS)
            out.append([("user", _stretch(rng, w) if rng.random() < 0.8 else w.upper() + "!!!"), ("assistant", rng.choice(GREET_REPLY))])
        else:
            w = rng.choice(REACT)
            out.append([("user", _stretch(rng, w) if rng.random() < 0.8 else w.upper()), ("assistant", rng.choice(REACT_REPLY))])
    return out


# ---- wym: confusion after an offer is answered by restating the offer; otherwise a polite repair
OFFERS = [("Want to hear another joke?", "another joke"), ("Should I try another one?", "another one"), ("Want another tip?", "another tip"), ("Would you like to hear a fun fact?", "a fun fact"),
          ("Want me to suggest something?", "a suggestion"), ("Do you want another idea?", "another idea")]
WYM = ["wym", "wdym", "wut", "wat", "what do u mean", "what do you mean by that?", "idk what that means", "that makes no sense", "?", "huh what", "wym tho", "i dont know what u mean",
       "what does that mean", "wym by that", "wait what", "u lost me"]
WYM_X = ["wym {x}?", "wdym {x}", "what do u mean {x}", "wut {x}?"]
WYM_XS = ["another one", "try another", "that", "tip", "by one", "idea"]
OFFER_FIX = ["I just asked if you'd like {o}. A yes or a no is fine!", "Sorry, that was unclear. I was offering {o}. Want it?", "I meant: would you like {o}? Just say yes or no."]
PLAIN_FIX = ["Sorry, I wasn't clear. Could you ask me again in a different way?", "My mistake, that was confusing. What would you like to know?", "Sorry about that! Say it again and I'll try once more."]
OPENERS = [("tell me a joke", "Why did the bicycle fall over? It was two tired."), ("give me a tip", "Try keeping a regular bedtime."), ("tell me something fun", "Octopuses have three hearts."),
           ("what should i do today", "How about a walk and a good book?")]


def wym(rng, n):
    out = []
    for _ in range(n):
        offer, o = rng.choice(OFFERS)
        u0, a0 = rng.choice(OPENERS)
        confused = rng.choice(WYM) if rng.random() < 0.6 else rng.choice(WYM_X).format(x=rng.choice(WYM_XS))
        if rng.random() < 0.65:                                           # confusion right after the model made an offer
            conv = [("user", u0), ("assistant", a0 + " " + offer), ("user", confused), ("assistant", rng.choice(OFFER_FIX).format(o=o))]
        else:
            conv = [("user", u0), ("assistant", a0), ("user", confused), ("assistant", rng.choice(PLAIN_FIX))]
        out.append(conv)
    return out


# ---- questions about coding ability
CODE_Q = ["can you code", "can u code", "do you code", "do you know how to code", "are you able to code", "can you program", "can you do coding", "do u program", "can you write programs",
          "are you good at coding", "can you help me code", "can you debug code", "do you know python", "do you know javascript", "can you code in python", "can u do code pls", "can you code a website",
          "are you a coding bot", "can you make apps", "could you code something for me"]
CODE_ABILITY_A = [a for a in CODE_A] + ["No, I can't code reliably. I'm a very small chat model, so I'd rather say so than hand you broken code. I'm happy to chat or explain an idea in plain words.",
                                          "Not really. Code isn't something I do well. What I can do is chat, answer simple questions and tell a short story or joke."]


def code_ability(rng, n):
    out = []
    for _ in range(n):
        q = rng.choice(CODE_Q)
        if rng.random() < 0.3:
            q += rng.choice(["?", " pls", " ?", " please"])
        elif rng.random() < 0.5:
            q += "?"
        conv = [("user", q), ("assistant", rng.choice(CODE_ABILITY_A))]
        if rng.random() < 0.3:                                            # a "yea cool"-type follow-up keeps chatting
            conv += [("user", rng.choice(["ok", "thats fine", "yea thats cool", "alright"])), ("assistant", rng.choice(["No problem! What else is on your mind?", "Sounds good! Anything else I can help with?"]))]
        out.append(conv)
    return out


def build(seed: int = 0):
    rng = random.Random(seed)
    return stretched(rng, 1500) + wym(rng, 1300) + code_ability(rng, 900)
