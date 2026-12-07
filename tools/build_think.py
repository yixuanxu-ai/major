#!/usr/bin/env python3
"""E17: rebuild chat sources with a written plan before every reply (major/think.py).
  python tools/build_think.py runs/data_mirror runs/data_think      -> runs/data_think/chat_th_<name>/{train,val}/000
Then: modal volume put --force major-vol runs/data_think/chat_th_<name> /data/chat_th_<name>"""
import json, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from major.data import ShardWriter, doc_hash, fit_chat  # noqa: E402
import re
from major import king  # noqa: E402
from major.think import make_examples, restyle, polish, build_ideas, build_puzzles, build_formats, build_poems, build_followups, build_smalltalk  # noqa: E402
from major.tokenizer import EOS_ID, Tokenizer  # noqa: E402
from tools.make_context_data import load_convs  # noqa: E402

NAMES = ["longctx"] if len(sys.argv) > 3 else ["smoltalk_conv", "everyday", "synth_t", "followup_t", "followup1", "knowledge", "cloze", "context3", "identity", "fix", "disengage", "offers",
         "longctx", "longctx2", "kjokes", "ktopics", "krephrase", "kfacts", "kfix", "ideas", "puzzles", "formats", "poems", "followups", "smalltalk", "convo", "unknown", "split", "chatabout", "unfinished", "capitals", "poems2", "mash", "doubt", "intros", "basics"]
LONG = {"longctx": 500, "longctx2": 1000}


_norm = lambda x: " ".join(re.sub(r"[^a-z0-9 ]", " ", x.lower()).split())
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _held(convs):
    held = {_norm(x) for f in ("battery_attractor.txt", "king_heldout.txt") for l in open(os.path.join(ROOT, "evals", f)) if l.strip() and not l.startswith("#") for x in l.strip().split("||")}
    return [c for c in convs if not any(_norm(x) in held for r, x in c if r == "user")]


def _king(n):
    """Regenerated from major/king.py (the disclaimer template is gone) with the held-out phrasings removed."""
    held = {_norm(x) for f in ("battery_attractor.txt", "king_heldout.txt") for l in open(os.path.join(ROOT, "evals", f)) if l.strip() and not l.startswith("#") for x in l.strip().split("||")}
    convs = king.build_topics(0) if n == "ktopics" else king.build_rephrase(0)
    return [c for c in convs if not any(_norm(x) in held for r, x in c if r == "user")]


def main(src, dst):
    tok = Tokenizer()
    for n in NAMES:
        convs = _king(n) if n in ("ktopics", "krephrase") else build_ideas() if n == "ideas" else build_puzzles() if n == "puzzles" else build_formats() if n == "formats" else build_poems() if n == "poems" else _held(getattr(__import__("major.think", fromlist=["x"]), "build_" + n)()) if n in ("chatabout", "unfinished", "capitals", "poems2", "mash", "doubt", "intros", "basics") else _held(__import__("major.think", fromlist=["x"]).build_split()) if n == "split" else _held(__import__("major.think", fromlist=["x"]).build_unknown()) if n == "unknown" else _held(__import__("major.convo", fromlist=["x"]).build(0, 3000)) if n == "convo" else _held(build_smalltalk()) if n == "smalltalk" else build_followups() if n == "followups" else load_convs(tok, src, f"chat_{n}")
        out = f"{dst}/chat_th_{n}"
        tr, va = ShardWriter(f"{out}/train/000", True), ShardWriter(f"{out}/val/000", True)
        st = dict(built=len(convs), too_long=0, train_docs=0, val_docs=0, planned=0)
        rng = random.Random(7)
        for conv in convs:
            isval = doc_hash("\n".join(x for _, x in conv)) % 100 < 3
            conv = polish(conv, rng)
            styled = conv if n in ("formats", "puzzles", "kfix", "reasoning", "mash") else restyle(conv, rng)
            for turns in make_examples(styled, rng, puzzle=(n == "puzzles")):
                ids, mask = tok.chat_example(turns)
                if len(ids) + 1 > LONG.get(n, 420):
                    st["too_long"] += 1
                    continue
                k = max(i for i, m in enumerate(mask) if m)                  # loss on the last reply only: the earlier replies are plain context
                while k >= 0 and mask[k]:
                    k -= 1
                mask = [0] * (k + 1) + mask[k + 1:]
                st["planned"] += 1
                (va if isval else tr).write(ids + [EOS_ID], mask + [0])
                st["val_docs" if isval else "train_docs"] += 1
        tr.close(); va.close()
        st.update(train_tokens=tr.n, val_tokens=va.n, source=f"chat_th_{n}", worker=0)
        json.dump(st, open(f"{out}/000.json", "w"), indent=1)
        print(json.dumps(st))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
