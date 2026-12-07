#!/usr/bin/env python3
"""E18: teacher chats -> filtered, plain-voiced training sources with plans.
  python tools/build_distill.py runs/distill/cont_raw.jsonl runs/data_think        -> chat_th_distill (+ chat_th_dfacts), runs/distill/{samples.jsonl,stats.json}
The teacher's own style is filtered out (length, openers, filler phrases, markdown, emoji, claims to be human); what is left is the plain voice the prompts asked for."""
import collections, json, os, random, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from major import synth as S  # noqa: E402
from major.convo import TEST_ENT  # noqa: E402
from major.data import ShardWriter, doc_hash, reject_reason  # noqa: E402
from major.think import make_examples, polish, restyle  # noqa: E402
from major.tokenizer import EOS_ID, Tokenizer  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
norm = lambda x: " ".join(re.sub(r"[^a-z0-9 ]", " ", x.lower()).split())
HELD = {norm(x) for f in ("battery_attractor.txt", "king_heldout.txt", "convo_test.txt") for l in open(os.path.join(ROOT, "evals", f)) if l.strip() and not l.startswith("#") for x in l.strip().split("||")}
TEST_WORDS = {w for v in TEST_ENT.values() for e in v for w in re.findall(r"[a-z]{4,}", e.lower())} - {"my"}
UNKNOWABLE = re.compile(r"\b(tomorrow|tonight|today|weather|forecast|sunrise|sunset|temperature outside|right now|currently|this week|this year|latest|news|price|stock)\b", re.I)
POLISH = re.compile(r"\b(certainly|absolutely|great question|i'?d be (happy|glad|delighted)|feel free|let me know if|as an ai|how can i (assist|help)|i hope this helps|delighted|fascinating|wonderful|vibrant|indeed|tapestry|delve|embark|thrilled|journey|that'?s (a )?(great|wonderful|fantastic|excellent)|sounds (great|wonderful|fantastic|amazing|lovely)|what a (great|wonderful|lovely))\b", re.I)
HUMAN = re.compile(r"\b(i've (been|seen|tried|visited|eaten|never (been|tried|seen))|i have (been|seen|tried|visited)|i (love|like|hate) (going|visiting) |my (wife|husband|kids?|children|mom|mother|dad|father|sister|brother|friend|friends|job|boss|house|dog|cat|garden|family|colleagues?)|i (work|live|grew up|was born|went to|studied|ate|slept|watched|visited)|when i was (a )?(kid|child|young)|last (night|week|summer) i)\b", re.I)
BAD = re.compile(r"[\*#`_]{1,}|^\s*(\d+\.|-)\s|https?:|\bhttp", re.M)
FIX = {"’": "'", "‘": "'", "“": '"', "”": '"', "—": ", ", "–": "-", "…": "...", " ": " "}


def proper_nouns(tok):
    """Words that are almost always capitalised in the mirrored (properly cased) chat data when they are not at the start of a sentence."""
    from tools.make_context_data import load_convs
    up, lo = collections.Counter(), collections.Counter()
    for name in ("smoltalk_conv", "knowledge", "synth_t", "followup_t"):
        for conv in load_convs(tok, os.path.join(ROOT, "runs", "data_mirror"), f"chat_{name}")[:6000]:
            for r, t in conv:
                if r != "assistant":
                    continue
                for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b([A-Za-z][a-z]+)\b", t):
                    (up if m.group(1)[0].isupper() else lo)[m.group(1).lower()] += 1
    return {w for w, n in up.items() if n >= 3 and n > 4 * lo[w] and w not in ("i", "i'm")}


ACRO = {"bc": "BC", "ad": "AD", "usa": "USA", "uk": "UK", "tv": "TV", "ai": "AI", "diy": "DIY", "ok": "OK", "dna": "DNA", "nasa": "NASA", "pm": "PM", "am": "AM"}


def recase(t, proper):
    """Sentence case for the assistant: first letter, after . ! ?, 'i' and its contractions, proper nouns, acronyms."""
    t = re.sub(r"\bi\b(?=[\s',.!?]|$)", "I", t)
    t = re.sub(r"\b([A-Za-z]+)\b", lambda m: ACRO.get(m.group(1).lower(), m.group(1).capitalize() if m.group(1).lower() in proper else m.group(1)), t)
    t = re.sub(r"\b(new|san|los|las|saint|mount|lake|mona|hong|sri|costa|south|north|east|west|great|big|eiffel|statue|golden|buenos|rio|el|la)\s+([A-Za-z]+)", lambda m: m.group(0) if m.group(1)[0].isupper() and m.group(2)[0].isupper() else (m.group(1).capitalize() + " " + m.group(2).capitalize()) if m.group(2).lower() in proper or m.group(2)[0].isupper() else m.group(0), t)
    t = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), t)
    return t


def clean(t):
    for a, b in FIX.items():
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t).strip()


def why_bad(conv, mode):
    if len(conv) < 4 or len(conv) > 8:
        return "turns"
    for r, t in conv:
        if not t.isascii() or BAD.search(t):
            return "ascii_or_markdown"
        if reject_reason(t, 0.12, 1):
            return "generic_filter"
        if norm(t) in HELD or (r == "user" and set(re.findall(r"[a-z]{4,}", t.lower())) & TEST_WORDS):
            return "held_out"
        w = len(t.split())
        if r == "assistant":
            if w < 3 or w > 32:
                return "assistant_length"
            if POLISH.search(t):
                return "polished_phrase"
            if HUMAN.search(t):
                return "claims_human"
            if t.count("!") > 1 or t.count("?") > 2:
                return "punctuation"
        elif w > 28:
            return "user_length"
    a = [t for r, t in conv if r == "assistant"]
    if len(set(a)) < len(a):
        return "repeats_itself"
    return None


def main(raw, out):
    tok = Tokenizer()
    global PROPER
    PROPER = proper_nouns(tok)
    rng = random.Random(3)
    st = collections.Counter(); seen = set(); samples = []
    srcs = {m: (ShardWriter(f"{out}/chat_th_{n}/train/000", True), ShardWriter(f"{out}/chat_th_{n}/val/000", True)) for m, n in (("cont", "distill"), ("fact", "dfacts"))}
    words = []
    for line in (sys.stdin if raw == "-" else open(raw)):
        if not line.startswith("{"):
            continue                                                          # progress text from `modal volume get` on stdout
        d = json.loads(line)
        conv = S.parse(d["text"]); st[f"{d['mode']}_raw"] += 1
        if not conv:
            st["parse_fail"] += 1; continue
        conv = [(r, clean(t)) for r, t in conv]
        why = why_bad(conv, d["mode"])
        if not why and d["mode"] == "fact" and any(UNKNOWABLE.search(t) or re.search(r"\b\d{3,}\b|\d+ ?(meters|km|miles|feet|kg|percent|%|degrees|years|liters)", t) for _, t in conv):
            why = "unknowable_or_numeric_fact"
        if why:
            st["drop_" + why] += 1; continue
        conv = [(r, recase(t, PROPER) if r == "assistant" else t) for r, t in conv]
        last = conv[-1][1]
        parts = re.split(r"(?<=[.!?])\s+", last)
        if len(parts) >= 2 and parts[-1].endswith("?") and len(" ".join(parts[:-1]).split()) >= 3 and rng.random() < 0.4:
            conv[-1] = ("assistant", " ".join(parts[:-1]))                         # the exchange can end on a statement: not every reply is a question
            st["trimmed_final_question"] += 1
        h = doc_hash("\n".join(t for _, t in conv))
        if h in seen:
            st["drop_dup"] += 1; continue
        seen.add(h)
        words += [len(t.split()) for r, t in conv if r == "assistant"]
        tr, va = srcs[d["mode"]]
        for turns in make_examples(restyle(polish(conv, rng), rng, 0.65), rng):
            ids, mask = tok.chat_example(turns)
            if len(ids) + 1 > 420:
                st["drop_too_long"] += 1; continue
            k = max(i for i, m in enumerate(mask) if m)
            while k >= 0 and mask[k]:
                k -= 1
            mask = [0] * (k + 1) + mask[k + 1:]
            (va if h % 100 < 3 else tr).write(ids + [EOS_ID], mask + [0])
            st[f"{d['mode']}_examples"] += 1
        st[f"{d['mode']}_kept"] += 1
        if rng.random() < 0.02:
            samples.append({"mode": d["mode"], "conv": conv})
    for m, (tr, va) in srcs.items():
        tr.close(); va.close()
        n = "distill" if m == "cont" else "dfacts"
        json.dump({"source": f"chat_th_{n}", "train_tokens": tr.n, "val_tokens": va.n, "worker": 0}, open(f"{out}/chat_th_{n}/000.json", "w"))
    st["mean_assistant_words"] = round(sum(words) / max(1, len(words)), 1)
    D = os.path.join(ROOT, "runs", "distill"); os.makedirs(D, exist_ok=True)
    json.dump(dict(st), open(os.path.join(D, "stats.json"), "w"), indent=1)
    with open(os.path.join(D, "samples.jsonl"), "w") as f:
        for s in samples:
            f.write(json.dumps(s) + "\n")
    print(json.dumps(dict(st), indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
