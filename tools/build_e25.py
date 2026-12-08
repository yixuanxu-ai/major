#!/usr/bin/env python3
"""E25 data for Major 1 Flash: E24 with the changes in major/e25.py. sums written for the calculator (major/e23.py; results carry no loss), otherwise as E22. E22: as E21 (E20b folders, old arithmetic removed, maths, follow-ups, contrast) with sentence answers, sums to 999, rates, "can you do math" and taking back odd words.  python tools/build_e25.py plain"""
import json, os, random, re, shutil, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from major import e20, e21, e23, e25, think
from major.data import ShardWriter
from major.tokenizer import EOS_ID, Tokenizer
from tools.make_context_data import load_convs
mode = sys.argv[1]; PLAIN = mode == "plain"; think.PLAIN = PLAIN
SRC, OUT = f"{e20.ROOT}/runs/data_e20b/{mode}", f"{e20.ROOT}/runs/data_e25/{mode}"
tok, rng = Tokenizer(), random.Random(5)
shutil.rmtree(OUT, ignore_errors=True); shutil.copytree(SRC, OUT)
EQ = re.compile(r"\d+ ?[-+x*/] ?\d+ ?=|calculator|double \d|half of \d", re.I)


CUT = [0]
e21.MATH_A = ["Yes! I have a small calculator built in, so plus, minus, times and divide are all fine. What would you like to work out?", "I can do sums and short word problems. I use a built-in calculator for the numbers. Want to try one?", "Yes, give me a sum and I'll work it out with my little calculator.",
              "I can! A calculator does the numbers for me, but I sometimes misread a question, so check anything important. What's the sum?"]


def write(name, examples, cap=420):
    """examples: [turns]; the loss is on the last reply only"""
    d = f"{OUT}/chat_th_{name}" if not name.startswith("chat_") else f"{OUT}/{name}"
    shutil.rmtree(d, ignore_errors=True); tr, va, drop = ShardWriter(f"{d}/train/000", True), ShardWriter(f"{d}/val/000", True), 0
    for i, t in enumerate(examples):
        if e20.leaks(t): drop += 1; continue
        ids, mask = tok.chat_example(t)
        if len(ids) + 1 > cap: continue
        k = max(j for j, m in enumerate(mask) if m)
        while k >= 0 and mask[k]: k -= 1
        if name == "maths":                                                    # the calculator writes the results, so they are not learned
            on = False
            for j, t_ in enumerate(ids):
                p = tok.sp.IdToPiece(t_)
                if on and ("\n" in p or not re.fullmatch(r"\u2581?[-0-9.undefi]+", p)): on = False
                if on: mask[j] = 0; CUT[0] += 1
                if p.endswith("=") and mask[j]: on = True
        (va if i % 100 == 7 else tr).write(ids + [EOS_ID], [0] * (k + 1) + mask[k + 1:] + [0])
    tr.close(); va.close(); json.dump({"source": os.path.basename(d), "train_tokens": tr.n, "val_tokens": va.n, "worker": 0}, open(f"{d}/000.json", "w")); print(f"{name}: {len(examples)} examples, {tr.n} tokens, {drop} blocked by the test filter", flush=True)


for s in ("chat_reasoning", "chat_tinymath", "chat_th_fix"):
    C = load_convs(tok, SRC, s); keep = [c for c in C if not EQ.search(c[-1][1])]; print(s, "kept", len(keep), "of", len(C))
    if keep: write(s, keep)
    else: shutil.rmtree(f"{OUT}/{s}")
M = []
for c in e25.build_maths(0, 52000):
    c = think.restyle(c, rng, .25)
    raw = PLAIN and rng.random() < .5                                          # Major 1 may see its own working in the history
    M.append([(r, t if raw or r == "user" else think.plain(t)) for r, t in c[:-1]] + [c[-1]])
write("maths", M)
F = []
for h, u, a, asks in e21.build_follow(0, 20000):
    c = think.restyle(h + [("user", u), ("assistant", a)], rng, .3)
    F.append(c if PLAIN else c[:-1] + [("assistant", f"Thinking:\n- asks: they ask about {asks}\n- key: {think._key(a)}\nAnswer: {a}")])
write("follow", F)
write("contrast", [t for c in e21.build_contrast() for t in think.make_examples(think.restyle(c, rng, .4), random.Random(1))[:1]])
for name, B in (("ability", e21.build_ability()), ("repair", e21.build_repair()), ("names", e25.build_names()), ("calm", e25.build_calm()), ("mixup", e25.build_mixup())):
    X = []
    for c, asks in B:
        c = think.restyle(c, rng, .3); a = c[-1][1]
        if not PLAIN or rng.random() < .5: c = [(r, t if r == "user" else think.plain(t)) for r, t in c[:-1]] + [c[-1]]      # the website leaves Major 1's working in the history, other programs may not
        X.append(c if PLAIN else c[:-1] + [("assistant", f"Thinking:\n- asks: they ask {asks}\n- key: {think._key(a)}\nAnswer: {a}")])
    write(name, X)
for s in ("chat_th_context3", "chat_th_identity"):                             # "can you do my math homework" -> "not good at programming": the only maths-ability examples it had
    C = load_convs(tok, SRC, s); keep = [c for c in C if not re.search(r"\bmaths?\b", c[-2][1], re.I)]; print(s, "kept", len(keep), "of", len(C)); write(s, keep)
print("result tokens without loss:", CUT[0])
# role play ("You are a park ranger. What is your name?" -> "My name's Emily Wilson") taught it to invent names
OWN = re.compile(r"\b(my name is|my name's|me name be|call me|they call me) (?!Major)[A-Z]|\bI(?:'m| am) (?:Dr\.|Professor|Captain|Chef|Nurse|Ranger|Detective|Emperor|[A-Z][a-z]+ [A-Z][a-z]+)")
for s in ("chat_th_smoltalk_conv", "chat_th_distill", "chat_th_convo"):
    C = load_convs(tok, SRC, s); keep = [c for c in C if not OWN.search(c[-1][1]) and not (re.search(r"\b(what('?s| is)|wat is) (your|ur) name|who are you\b", c[-2][1], re.I) and "Major" not in c[-1][1])]
    print(s, "kept", len(keep), "of", len(C))
    if len(keep) < len(C): write(s, keep)

# Long chats that end in an ordinary message. Before this, 98% of chats with 350+ tokens of history ended in "what did I say my X was?", so in any long chat the model recalled facts nobody had given it.
from major import e25, longctx
write("memory", e25.build_memory(longctx._fillers([c for n in ("synth_t", "followup_t", "knowledge", "everyday") for c in load_convs(tok, OUT, f"chat_th_{n}")], rng)), cap=508)
size = lambda c: sum(len(tok.sp.EncodeAsIds(t)) + 6 for _, t in c)
pool = {s: load_convs(tok, OUT, f"chat_th_{s}") for s in ("memory", "convo", "distill", "everyday", "synth_t", "knowledge", "maths", "follow", "xfacts", "names", "calm", "mixup", "repair", "smalltalk", "unfinished", "ability", "kjokes", "chatabout")}
PAST = [(s, c) for s in ("convo", "distill", "everyday", "synth_t", "knowledge", "xfacts", "maths", "smalltalk") for c in rng.sample(pool[s], min(len(pool[s]), 2500)) if size(c) < 170]
END = {"convo": 14, "distill": 16, "everyday": 5, "maths": 14, "follow": 6, "xfacts": 9, "names": 9, "calm": 6, "mixup": 7, "repair": 3, "smalltalk": 4, "unfinished": 2, "ability": 2, "kjokes": 3, "chatabout": 3, "memory": 12}
X, FACT = [], ["i live in {}", "my favourite food is {}", "my dog is called {}"]
while len(X) < 8000:
    s = rng.choices(list(END), list(END.values()))[0]; last = rng.choice(pool[s]); room = rng.choice([200, 280, 340, 400, 440, 470, 490]) - size(last); past = []
    if s not in ("names", "memory") and rng.random() < .3:                    # a fact was given, and this message still does not ask for it
        n = rng.choice(e25.NAMES); past = [("user", rng.choice(e25.HELLO).format(n=n)), ("assistant", rng.choice(e25.HELLO_A).format(n=n))]
    for _ in range(40):
        k, c = rng.choice(PAST)
        if s in ("names", "memory") and any(longctx.PERSONAL.search(t) or re.search(r"\bname\b|\bi'?m [A-Z]", t) for r, t in c if r == "user"): continue
        if size(past) + size(c) > room: 
            if size(past) > room - 45: break
            continue
        past += [(r, t if r == "user" or rng.random() < .5 else think.plain(t)) for r, t in c]
    if size(past) >= 120: X.append(past + last)
print("history tokens, quartiles:", [sorted(size(c[:-2]) for c in X)[len(X) * q // 4] for q in (1, 2, 3)])
write("longchat", X, cap=508)
