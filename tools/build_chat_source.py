#!/usr/bin/env python3
"""Write a hand-/program-generated conversation set as a chat source (token
shards + mask), decontaminated against the 100 eval prompts.

  python tools/build_chat_source.py reasoning runs/data_mirror/chat_reasoning [--n 3500]
  python tools/build_chat_source.py identity  runs/data_mirror/chat_identity

then: modal volume put --force major-vol runs/data_mirror/chat_reasoning /data/chat_reasoning
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from major import chatfix, cloze, disengage, identity, king, kfix, longctx, offers, reasoning  # noqa: E402
from major.data import ShardWriter, doc_hash, fit_chat, reject_reason  # noqa: E402
from major.synth import contaminated  # noqa: E402
from major.tokenizer import Tokenizer  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("which", choices=["identity", "reasoning", "cloze", "fix", "disengage", "offers", "longctx", "tinymath", "kjokes", "ktopics", "krephrase", "kfacts", "kfix", "longctx2"])
    ap.add_argument("out")
    ap.add_argument("--n", type=int, default=3500)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-tokens", type=int, default=256, help="whole-conversation token limit (512 for the long-context set)")
    ap.add_argument("--pools-root", default=os.path.join(ROOT, "runs", "data_mirror"))
    ap.add_argument("--topic-filter", action="store_true", help="drop conversations whose user turns mention eval-set subjects")
    a = ap.parse_args()
    tok = Tokenizer()
    from tools.make_context_data import load_convs
    convs = {"identity": lambda: identity.build(a.seed), "reasoning": lambda: reasoning.build(a.n, a.seed),
             "cloze": lambda: cloze.build(a.seed), "fix": lambda: chatfix.build(a.seed), "disengage": lambda: disengage.build(a.seed), "offers": lambda: offers.build(a.seed), "tinymath": lambda: chatfix.tiny_table(__import__("random").Random(a.seed), 3),
             "kjokes": lambda: king.build_jokes(a.seed), "ktopics": lambda: king.build_topics(a.seed), "krephrase": lambda: king.build_rephrase(a.seed), "kfacts": lambda: king.build_facts(a.seed), "kfix": lambda: kfix.build(a.seed),
             "longctx2": lambda: longctx.build(tok, [c for n in ("chat_synth_t", "chat_followup_t", "chat_knowledge") for c in load_convs(tok, a.pools_root, n)], 3500, a.seed + 1, budget=1000, kmin=10, kmax=24),
             "longctx": lambda: longctx.build(tok, [c for n in ("chat_synth_t", "chat_followup_t", "chat_knowledge") for c in load_convs(tok, a.pools_root, n)], 4500, a.seed)}[a.which]()
    from major.synth import mentions_eval_topic
    evalp = [l.strip() for f in ("prompts_100.txt", "prompts_v3.txt") for l in open(os.path.join(ROOT, "evals", f))
             if l.strip() and not l.startswith("#")]
    tr, va = ShardWriter(f"{a.out}/train/000", True), ShardWriter(f"{a.out}/val/000", True)
    norm = lambda t: " ".join(re.sub(r"[^a-z0-9 ]", " ", t.lower()).split())
    battery = {norm(x) for f in ("battery_attractor.txt", "king_heldout.txt") for l in open(os.path.join(ROOT, "evals", f)) if l.strip() and not l.startswith("#") for x in l.strip().split("||")}
    st = dict(built=len(convs), battery=0, topic=0, contaminated=0, filtered=0, dup=0, too_long=0, train_docs=0, val_docs=0)
    seen, dropped = set(), []
    for conv in convs:
        if any(norm(t) in battery for r, t in conv if r == "user"):
            st["battery"] += 1
            continue
        if (a.topic_filter or a.which == "fix") and any(mentions_eval_topic(t) for r, t in conv if r == "user"):
            st["topic"] += 1
            continue
        if any(contaminated(t, evalp) for r, t in conv if r == "user"):
            st["contaminated"] += 1
            dropped.append(conv[0][1])
            continue
        # arithmetic is digit-heavy by design: the generic "math" filter is skipped for turns that contain digits
        if any(reject_reason(t, 0.45, 1) for _, t in conv if not (a.which in ("fix", "reasoning") and re.search(r"\d", t))):
            st["filtered"] += 1
            continue
        h = doc_hash("\n".join(t for _, t in conv))
        if h in seen:
            st["dup"] += 1
            continue
        seen.add(h)
        fit = fit_chat(tok, conv, a.max_tokens)
        if fit is None:
            st["too_long"] += 1
            continue
        isval = h % 100 < 3
        (va if isval else tr).write(*fit)
        st["val_docs" if isval else "train_docs"] += 1
    tr.close()
    va.close()
    st.update(train_tokens=tr.n, val_tokens=va.n, source=f"chat_{a.which}", worker=0)
    json.dump(st, open(f"{a.out}/000.json", "w"), indent=1)
    print(json.dumps(st))
    if dropped:
        print("dropped as eval-overlapping:", dropped[:10])


if __name__ == "__main__":
    main()
