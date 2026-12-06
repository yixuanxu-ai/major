#!/usr/bin/env python3
"""Build `chat_context`: SFT data that teaches (1) topic switches and (2) noisy input.

(1) Splice: a short conversation about topic A, then an abrupt, unrelated
    question B (often prefixed "anyway," / "random question:"). The reply to B
    must answer B only, not drift back to A. A and B come from sources that are
    already decontaminated against the eval prompts.
(2) Noise: casual typing (no apostrophes, "whats", "u", "da", swapped or dropped
    letters, no capitals) on the user turns, with the clean reply unchanged.

  python tools/make_context_data.py --root runs/data_mirror --out runs/data_mirror/chat_context

--root must hold chat_synth, chat_followup, chat_everyday, chat_identity
(train split). Output layout matches the other chat sources (train/val shards +
000.json), so it can be `modal volume put` into /data/chat_context.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from major.data import ShardWriter, TokenSource, doc_hash, fit_chat, reject_reason  # noqa: E402
from major.synth import contaminated  # noqa: E402
from major.tokenizer import EOS_ID, IM_END_ID, IM_START_ID, Tokenizer  # noqa: E402

SOURCES = ["chat_synth", "chat_followup", "chat_everyday", "chat_identity"]   # clean conversational pools only
SWITCH = ["", "", "", "anyway, ", "ok, different question: ", "random question: ", "btw, ",
          "unrelated, but ", "sorry, quick question: ", "ok now, ", "also, ", "hey, one more thing: "]


def load_convs(tok, root, name, split="train"):
    ts = TokenSource(root, name, split)
    out = []
    st, en = ts.examples()
    for a, b in zip(st, en):
        ids, _ = ts.read(int(a), int(b - a))
        ids = [int(i) for i in ids if int(i) != EOS_ID]
        turns, cur = [], None
        for i in ids:
            if i == IM_START_ID:
                cur = []
            elif i == IM_END_ID and cur is not None:
                text = tok.decode(cur)
                role, _, body = text.strip().partition("\n")
                if role.strip() in ("user", "assistant"):
                    turns.append((role.strip(), body.strip()))
                cur = None
            elif cur is not None:
                cur.append(i)
        if turns and turns[0][0] == "user" and all(
                r == ("user" if k % 2 == 0 else "assistant") for k, (r, _) in enumerate(turns)):
            if len(turns) % 2:
                turns = turns[:-1]
            if turns:
                out.append(turns)
    return out


# Reactions to the assistant's OWN last reply. The reply acknowledges and moves on; it must never repeat the earlier
# answer (user transcript: "ooo not bad" after a poem made the model print the poem again).
POS_REACT = ["ooo not bad", "nice", "lol nice", "yea nice", "thats cool", "ooo thats nice", "not bad", "cool", "wow ok",
             "haha good one", "yea thats good", "i like it", "ok nice", "great thanks", "oh cool", "thats actually good"]
NEG_REACT = ["meh", "thats not right", "hmm not really", "that doesnt sound right", "nah", "eh thats weird", "thats wrong",
             "i dont think so", "ok that was bad"]
POS_REPLY = ["Thanks! Want me to try another one, or talk about something else?", "Glad you liked it! What would you like to do next?",
             "Happy to hear that! Is there anything else you'd like to know?", "Nice! Let me know if you want more.",
             "Thanks, that's kind of you to say! What else is on your mind?", "Awesome! Want to try something different?"]
NEG_REPLY = ["Sorry about that! I'm a small model and I get things wrong. Want me to try again?",
             "Fair enough, I make mistakes. Tell me what's off and I'll try to fix it.",
             "Oops, my bad. Want me to have another go?", "You could be right. I'm tiny and I slip up sometimes. What should it say?"]


def ntok(tok, turns):
    return len(tok.encode(" ".join(t for _, t in turns)))


# ------------------------------------------------------------------ noise
SLANG = [(r"\bwhat's\b", "whats"), (r"\bthat's\b", "thats"), (r"\bit's\b", "its"), (r"\bI'm\b", "im"),
         (r"\bdon't\b", "dont"), (r"\bcan't\b", "cant"), (r"\bhow's\b", "hows"), (r"\bwhere's\b", "wheres"),
         (r"\byou\b", "u"), (r"\byour\b", "ur"), (r"\bthe\b", "da"), (r"\bplease\b", "pls"),
         (r"\bthanks\b", "thx"), (r"\bbecause\b", "cuz"), (r"\bgoing to\b", "gonna"),
         (r"\bwant to\b", "wanna"), (r"\bhey\b", "heyy"), (r"\bhello\b", "helo")]


def noisy(text, rng):
    t = text
    for pat, rep in SLANG:
        if rng.random() < 0.5:
            t = re.sub(pat, rep, t, flags=re.I)
    words = t.split(" ")
    for k in range(len(words)):
        w = words[k]
        if len(w) > 4 and rng.random() < 0.12:
            j = rng.randrange(1, len(w) - 2)
            if rng.random() < 0.6:
                w = w[:j] + w[j + 1] + w[j] + w[j + 2:]          # swap two letters
            else:
                w = w[:j] + w[j + 1:]                               # drop a letter
            words[k] = w
    t = " ".join(words)
    if rng.random() < 0.15:
        t = rng.choice(["bro ", "dude ", "yo ", "hey man ", "ok so ", "uh ", "lol ", "yo bro "]) + t
    if rng.random() < 0.7:
        t = t.lower()
    if rng.random() < 0.5:
        t = t.rstrip("?.!")
    return t if t != text else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--evals", default=os.path.join(os.path.dirname(__file__), "..", "evals", "prompts_100.txt"))
    ap.add_argument("--n-splice", type=int, default=6000)
    ap.add_argument("--n-noise", type=int, default=3000)
    ap.add_argument("--pools", default=",".join(SOURCES), help="comma-separated source names under --root")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    tok = Tokenizer()
    evalp = [l.strip() for l in open(a.evals) if l.strip() and not l.startswith("#")]
    pools = {}
    for n in a.pools.split(","):
        try:
            pools[n] = load_convs(tok, a.root, n)
            print(n, len(pools[n]), "conversations")
        except FileNotFoundError:
            print("missing", n)
    allc = [c for v in pools.values() for c in v]
    # topic pool A: 1-2 exchanges, <= 130 tokens; question pool B: first exchange, short answer
    A = [c[:min(len(c), 4)] for c in allc]
    A = [c for c in A if 25 <= ntok(tok, c) <= 130]
    B = [c[:2] for c in allc if ntok(tok, c[:2]) <= 70 and len(c[1][1].split()) <= 45]
    print("A pool", len(A), "B pool", len(B))

    convs = []
    for _ in range(a.n_splice):
        ca, cb = rng.choice(A), rng.choice(B)
        if ca[0][1] == cb[0][1]:
            continue
        q = rng.choice(SWITCH) + cb[0][1][0].lower() + cb[0][1][1:] if rng.random() < 0.5 else \
            rng.choice(SWITCH) + cb[0][1]
        convs.append(list(ca) + [("user", q.strip()), cb[1]])
    react = []
    for c in rng.sample(allc, min(len(allc), 2600)):
        if len(c) % 2 or len(c) > 4 or ntok(tok, c) > 150:
            continue
        pos = rng.random() < 0.7
        react.append(list(c) + [("user", rng.choice(POS_REACT if pos else NEG_REACT)),
                               ("assistant", rng.choice(POS_REPLY if pos else NEG_REPLY))])
    convs += react
    base = [c for c in allc if len(c) <= 2]
    for _ in range(a.n_noise):
        c = rng.choice(base)
        nu = noisy(c[0][1], rng)
        if nu:
            convs.append([("user", nu)] + list(c[1:]))
    for c in pools.get("chat_identity", []):                      # casual variants of every identity question
        for _ in range(2):
            nu = noisy(c[0][1], rng)
            if nu:
                convs.append([("user", nu)] + list(c[1:]))
    rng.shuffle(convs)

    os.makedirs(a.out, exist_ok=True)
    tr, va = ShardWriter(f"{a.out}/train/000", True), ShardWriter(f"{a.out}/val/000", True)
    st = dict(built=len(convs), contaminated=0, filtered=0, dup=0, too_long=0, train_docs=0, val_docs=0)
    seen, shown = set(), []
    for conv in convs:
        if any(contaminated(t, evalp) for r, t in conv if r == "user"):
            st["contaminated"] += 1
            continue
        if any(reject_reason(t, 0.12, 1) for _, t in conv):
            st["filtered"] += 1
            continue
        h = doc_hash("\n".join(t for _, t in conv))
        if h in seen:
            st["dup"] += 1
            continue
        seen.add(h)
        fit = fit_chat(tok, conv)
        # fit_chat keeps the longest prefix that fits; require ALL turns (incl. the
        # spliced question) to survive, else the example would silently lose B.
        if fit is None or sum(1 for i in fit[0] if i == IM_START_ID) != len(conv):
            st["too_long"] += 1
            continue
        (va if h % 100 < 3 else tr).write(*fit)
        st["val_docs" if h % 100 < 3 else "train_docs"] += 1
        if len(shown) < 6 and len(conv) >= 4:
            shown.append(conv)
    tr.close()
    va.close()
    st.update(train_tokens=tr.n, val_tokens=va.n, source="chat_context", worker=0)
    json.dump(st, open(f"{a.out}/000.json", "w"), indent=1)
    print(json.dumps(st))
    for c in shown:
        print("---")
        for r, t in c:
            print(f"  {r[0].upper()}: {t[:110]}")


if __name__ == "__main__":
    main()
