#!/usr/bin/env python3
"""Re-parse saved teacher outputs (raw_outputs.jsonl) into a chat source, locally and for free.

  python tools/rebuild_synth_from_raw.py runs/synth_raw.jsonl runs/data_mirror/chat_synth chat_synth
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from major import synth as S  # noqa: E402
from major.data import ShardWriter, doc_hash, fit_chat, reject_reason  # noqa: E402
from major.tokenizer import Tokenizer  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The assistant is Major, a small program: it has no family, body, past or favourites.
CLAIMS = re.compile(
    r"\b(my (favou?rite|family|friends?|wife|husband|kids?|mom|mum|dad|dog|cat|job|weekend|childhood)"
    r"|i (really )?(love|enjoy|adore|prefer|like) (to )?(playing|watching|eating|reading|visiting|going|cooking|"
    r"hiking|walking|traveling|travelling|listening|baking|swimming|running|painting|drawing|gardening|music|"
    r"movies|pizza|football|soccer|basketball|coffee|tea|chocolate)"
    r"|i('ve| have) (been|visited|watched|seen|tried|read)|i (went|watched|ate|visited|saw|tried|played|read)\b"
    r"|i'?m (a big fan|from|an? (nurse|teacher|student|doctor|writer|chef)))", re.I)
GREET_OK = re.compile(r"^(hi|hello|hey|hiya|howdy|yo|sup|good|greetings|nice|welcome)\b", re.I)


def persona_leak(conv):
    first_user, first_reply = conv[0][1], conv[1][1]
    if len(first_user.split()) <= 3 and (len(first_reply.split()) > 14 or not GREET_OK.match(first_reply)):
        return True                                   # bare greeting answered with an invented topic
    return any(CLAIMS.search(t) for r, t in conv if r == "assistant")


def main():
    raw_path, out, name = sys.argv[1:4]
    topic_filter = "--topic-filter" in sys.argv       # drop conversations on eval-set subjects
    evalp = [l.strip() for f in ("prompts_100.txt", "prompts_v3.txt")
             for l in open(os.path.join(ROOT, "evals", f)) if l.strip() and not l.startswith("#")]
    tok = Tokenizer()
    tr, va = ShardWriter(f"{out}/train/000", True), ShardWriter(f"{out}/val/000", True)
    st = dict(raw=0, parse_fail=0, persona_leak=0, topic=0, contaminated=0, filtered=0, dup=0, too_long=0, train_docs=0, val_docs=0)
    seen, samples = set(), []
    for line in open(raw_path):
        st["raw"] += 1
        conv = S.parse(json.loads(line))
        if not conv:
            st["parse_fail"] += 1
            continue
        if persona_leak(conv):
            st["persona_leak"] += 1
            continue
        if topic_filter and any(S.mentions_eval_topic(t) for r, t in conv if r == "user"):
            st["topic"] += 1
            continue
        if any(S.contaminated(t, evalp) for r, t in conv if r == "user"):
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
        if fit is None or sum(1 for i in fit[0] if i == 4) != len(conv):
            st["too_long"] += 1                      # keep only conversations that fit whole
            continue
        isval = h % 100 < 3
        (va if isval else tr).write(*fit)
        st["val_docs" if isval else "train_docs"] += 1
        if len(samples) < 40:
            samples.append(conv)
    tr.close()
    va.close()
    st.update(train_tokens=tr.n, val_tokens=va.n, source=name, worker=0)
    json.dump(st, open(f"{out}/000.json", "w"), indent=1)
    json.dump(samples, open(f"{out}/samples.json", "w"), indent=1)
    print(json.dumps(st))


if __name__ == "__main__":
    main()
