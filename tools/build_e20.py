#!/usr/bin/env python3
"""E20 training data for both models from the same conversations: runs/data_e20/think (a plan before the reply) and runs/data_e20/plain (Major 1).
  python tools/build_e20.py think|plain [facts]       facts: only the curated facts are new, everything else is as in E19 (E20b). needs runs/distill/cont_raw.jsonl (modal volume get major-vol synth/cont_raw.jsonl)
Every example goes through fix_creator, emphasise and, last of all, the leak filter (major/e20.py)."""
import json, os, random, shutil, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from major import convo, e20, think
from major.data import ShardWriter, doc_hash
from major.tokenizer import EOS_ID, Tokenizer
from tools import build_distill, build_think

mode = sys.argv[1]
ONLY_FACTS = "facts" in sys.argv[2:]
OUT = f"{e20.ROOT}/runs/data_e20{'b' if ONLY_FACTS else ''}/{mode}"
think.PLAIN = mode == "plain"
dropped, total = {}, {}
make0, polish0 = think.make_examples, think.polish


def make(conv, rng, puzzle=False, src="other"):
    ex = make0(conv, rng, puzzle)
    keep = [t for t in ex if not e20.leaks(t)]
    total[src] = total.get(src, 0) + len(ex); dropped[src] = dropped.get(src, 0) + len(ex) - len(keep)
    return keep


polish = polish0 if ONLY_FACTS else lambda conv, rng: e20.emphasise(e20.fix_creator(polish0(conv, rng), rng), rng)
for m in (build_think, build_distill):
    m.make_examples, m.polish = make, polish
build_think.NAMES = [n for n in build_think.NAMES if n not in ("longctx2", "kfacts", "capitals")]      # 1,024-token set; replaced by the curated facts
build_think.main(f"{e20.ROOT}/runs/data_mirror", OUT)
build_distill.main(f"{e20.ROOT}/runs/distill/cont_raw.jsonl", OUT)
shutil.rmtree(f"{OUT}/chat_th_dfacts", ignore_errors=True)                                             # the teacher's facts had errors
tok = Tokenizer()
pre = [c[:2 * k] for c in convo.build(5, 1500) for k in (1, 2) if len(c) >= 2 * k]
for n, convs, p in (("xfacts", e20.build_facts(0, 30000, pre), .35), ("creator", e20.build_creator(), .5), ("social", e20.build_social(), .5), ("chain", e20.build_chain(), .2), ("junk", e20.build_junk(), 0))[:1 if ONLY_FACTS else None]:
    tr, va, rng = ShardWriter(f"{OUT}/chat_th_{n}/train/000", True), ShardWriter(f"{OUT}/chat_th_{n}/val/000", True), random.Random(11)
    for conv in convs:
        c = e20.emphasise(think.restyle(conv, rng, p), rng, 0 if n == "junk" or ONLY_FACTS else .06)
        idx = [i for i, (r, _) in enumerate(c) if r == "assistant"][-1]
        for turns in make(c[:idx + 1], random.Random(1), "mash" if n == "junk" else False, n)[:1]:     # the last reply only
            ids, mask = tok.chat_example(turns)
            if len(ids) + 1 > 420: continue
            k = max(i for i, m in enumerate(mask) if m)
            while k >= 0 and mask[k]: k -= 1
            (va if doc_hash(str(conv)) % 100 < 1 else tr).write(ids + [EOS_ID], [0] * (k + 1) + mask[k + 1:] + [0])
    tr.close(); va.close(); json.dump({"source": f"chat_th_{n}", "train_tokens": tr.n, "val_tokens": va.n, "worker": 0}, open(f"{OUT}/chat_th_{n}/000.json", "w")); print(n, len(convs), tr.n, flush=True)
for n in ("chat_reasoning", "chat_tinymath"):
    shutil.copytree(f"{e20.ROOT}/runs/data_mirror/{n}", f"{OUT}/{n}", dirs_exist_ok=True)
print("dropped by the leak filter:", {k: f"{dropped[k]}/{total[k]}" for k in total})
