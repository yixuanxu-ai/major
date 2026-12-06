"""Long-context conversations: a fact is stated early, several natural exchanges follow, then the user asks about it (E14).

Why: Major's attention window is 256 tokens, so after ~8 exchanges early turns fall out of view ("it forgets stuff"). Training
with a wider window (512) only helps if the data actually asks the model to use the far past, so here the question comes
150-450 tokens after the fact. Fillers are real teacher-written exchanges (chat_synth_t / followup / knowledge), filtered to
contain no personal facts that could conflict. Answers are exact by construction.
"""
from __future__ import annotations

import random
import re

FACTS = [  # (statement templates, question templates, answer template, values)
    (["my name is {v}", "im {v} btw", "call me {v}", "the name's {v}"], ["whats my name", "what was my name again?", "do you remember my name?", "remind me, what did i say my name was?"],
     "Your name is {v}.", ["Priya", "Tobias", "Mina", "Jorge", "Hana", "Dmitri", "Amara", "Kenji", "Lucia", "Sven", "Farah", "Ewan", "Noor", "Rafael", "Ingrid", "Tavi"]),
    (["i live in {v}", "im from {v}", "i just moved to {v}"], ["where do i live", "where did i say i live?", "what city did i mention earlier?", "what was the place i said im from?"],
     "You said you live in {v}.", ["Lisbon", "Toronto", "Nairobi", "Osaka", "Denver", "Berlin", "Lima", "Cairo", "Oslo", "Perth", "Quito", "Seoul"]),
    (["my favorite color is {v}", "i love the color {v}"], ["whats my favorite color", "which color did i say i like?", "what color did i tell you?"],
     "You said your favorite color is {v}.", ["green", "orange", "purple", "teal", "yellow", "red", "pink", "navy"]),
    (["my hamster is called {v}", "i have a hamster named {v}", "my parrot is named {v}", "my turtle is called {v}"],
     ["whats my pet called", "what was my pets name again?", "do you remember my pets name?"], "Your pet is called {v}.",
     ["Biscuit", "Nugget", "Pepper", "Waffles", "Mochi", "Cosmo", "Pickle", "Toast", "Ziggy", "Clover"]),
    (["i work as a {v}", "my job is {v}"], ["what do i do for work", "what job did i say i have?", "do you remember my job?"], "You said you work as a {v}.",
     ["nurse", "teacher", "plumber", "designer", "mechanic", "baker", "developer", "chef", "pilot", "electrician"]),
    (["my favorite food is {v}", "i really love {v}"], ["what food did i say i like", "whats my favorite food again", "what was the food i mentioned?"],
     "You said you love {v}.", ["ramen", "tacos", "dumplings", "lasagna", "falafel", "pancakes", "sushi", "curry"]),
    (["my sister is called {v}", "my brother is named {v}", "my best friend is {v}"], ["whats my sisters name", "who did i say my best friend was?", "what was my brothers name?"],
     None, ["Anya", "Leo", "Maren", "Joss", "Ilsa", "Theo", "Nadia", "Ravi"]),
]
PERSONAL = re.compile(r"\b(my name|i live|i'?m from|my favou?rite|call me|i work|my job|my (sister|brother|friend|pet|dog|cat|hamster))\b", re.I)


def _fillers(convs, rng):
    """(user, assistant) exchanges from natural conversations, with no personal facts and short enough to chain."""
    out = []
    for c in convs:
        us = [t for r, t in c if r == "user"]
        ass = [t for r, t in c if r == "assistant"]
        for u, a in zip(us, ass):
            if 3 <= len(u.split()) <= 22 and 4 <= len(a.split()) <= 40 and not PERSONAL.search(u + " " + a) and "\n" not in a:
                out.append((u, a))
    rng.shuffle(out)
    return out


def _tok_len(tok, conv):
    return len(tok.encode(" ".join(f"{r}: {t}" for r, t in conv))) + 6 * len(conv)


def build(tok, convs, n=3000, seed=0, budget=500, kmin=3, kmax=11):
    rng = random.Random(seed)
    pool = _fillers(convs, rng)
    out, tries = [], 0
    while len(out) < n and tries < n * 6:
        tries += 1
        st, qs, ans, vals = rng.choice(FACTS)
        v = rng.choice(vals)
        stmt = rng.choice(st).format(v=v)
        if ans is None:                                      # relatives: answer mirrors the relation that was stated
            rel = re.search(r"(sister|brother|best friend)", stmt).group(1)
            q = rng.choice([x for x in qs if rel.split()[-1] in x] or qs)
            a = f"You said your {rel} is {v}."
        else:
            q, a = rng.choice(qs), ans.format(v=v)
        k = rng.randint(kmin, kmax)
        picks = rng.sample(pool, min(len(pool), kmax + 2))              # sampled, not consumed, so long chains can reuse the pool
        conv = [("user", stmt), ("assistant", rng.choice(["Nice to know!", "Got it, thanks for telling me!", "Cool, I'll remember that for this chat.", "Noted! What else is on your mind?"]))]
        for fi in range(k):
            conv += list(zip(("user", "assistant"), picks[fi]))
            if _tok_len(tok, conv) > budget - 40:
                break
        conv += [("user", q), ("assistant", a)]
        if _tok_len(tok, conv) <= budget and _tok_len(tok, conv) > 150:
            out.append(conv)
    return out
