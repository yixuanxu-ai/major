#!/usr/bin/env python3
"""E22 data: as E21 (E20b folders, old arithmetic removed, maths, follow-ups, contrast) with sentence answers, sums to 999, rates, "can you do math" and taking back odd words.  python tools/build_e22.py think|plain"""
import json, os, random, re, shutil, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from major import e20, e21, think
from major.data import ShardWriter
from major.tokenizer import EOS_ID, Tokenizer
from tools.make_context_data import load_convs
mode = sys.argv[1]; PLAIN = mode == "plain"; think.PLAIN = PLAIN
SRC, OUT = f"{e20.ROOT}/runs/data_e20b/{mode}", f"{e20.ROOT}/runs/data_e22/{mode}"
tok, rng = Tokenizer(), random.Random(5)
shutil.rmtree(OUT, ignore_errors=True); shutil.copytree(SRC, OUT)
EQ = re.compile(r"\d+ ?[-+x*/] ?\d+ ?=|calculator|double \d|half of \d", re.I)


def write(name, examples):
    """examples: [turns]; the loss is on the last reply only"""
    d = f"{OUT}/chat_th_{name}" if not name.startswith("chat_") else f"{OUT}/{name}"
    shutil.rmtree(d, ignore_errors=True); tr, va, drop = ShardWriter(f"{d}/train/000", True), ShardWriter(f"{d}/val/000", True), 0
    for i, t in enumerate(examples):
        if e20.leaks(t): drop += 1; continue
        ids, mask = tok.chat_example(t)
        if len(ids) + 1 > 420: continue
        k = max(j for j, m in enumerate(mask) if m)
        while k >= 0 and mask[k]: k -= 1
        (va if i % 100 == 7 else tr).write(ids + [EOS_ID], [0] * (k + 1) + mask[k + 1:] + [0])
    tr.close(); va.close(); json.dump({"source": os.path.basename(d), "train_tokens": tr.n, "val_tokens": va.n, "worker": 0}, open(f"{d}/000.json", "w")); print(f"{name}: {len(examples)} examples, {tr.n} tokens, {drop} blocked by the test filter", flush=True)


for s in ("chat_reasoning", "chat_tinymath", "chat_th_fix"):
    C = load_convs(tok, SRC, s); keep = [c for c in C if not EQ.search(c[-1][1])]; print(s, "kept", len(keep), "of", len(C))
    if keep: write(s, keep)
    else: shutil.rmtree(f"{OUT}/{s}")
M = []
for c in e21.build_maths(0, 60000):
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
for name, B in (("ability", e21.build_ability()), ("repair", e21.build_repair())):
    X = []
    for c, asks in B:
        c = think.restyle(c, rng, .3); a = c[-1][1]
        X.append(c if PLAIN else c[:-1] + [("assistant", f"Thinking:\n- asks: they ask {asks}\n- key: {think._key(a)}\nAnswer: {a}")])
    write(name, X)
for s in ("chat_th_context3", "chat_th_identity"):                             # "can you do my math homework" -> "not good at programming": the only maths-ability examples it had
    C = load_convs(tok, SRC, s); keep = [c for c in C if not re.search(r"\bmaths?\b", c[-2][1], re.I)]; print(s, "kept", len(keep), "of", len(C)); write(s, keep)
