#!/usr/bin/env python3
"""python tools/score_e20.py replies.jsonl [-v]   (replies to evals/e20_test.txt from tools/eval_planned.py)"""
import collections, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ans = lambda t: (re.match(r"^\s*Thinking:.*?Answer:\s*(.*)$", t, re.S) or [None, t])[1].strip()
NUM = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12"}
STOP = set("a an the is are was were of in on at for and or to that who with by from as it its like very most many much kind people person thing used known about your our we you can".split())
W = lambda t: [NUM.get(w, w) for w in re.findall(r"[a-z0-9]+", t.lower().replace(",", ""))]
STEM = lambda w: re.sub(r"(ing|ies|es|s|ed)$", "", w) if len(w) > 4 else w
STOCK = re.compile(r"let me know if|anything else|how can i (help|assist)|what would you like to (chat|talk|say)|feel free|happy to help|glad i could|you're welcome", re.I)
PATIENT = re.compile(r"take your time|no rush|go on|go ahead|listening|what were you|what's on your mind|i'm here|what happened|tell me", re.I)


def fact_ok(m, r):
    key, got = [w for w in W(m["key"]) if w not in STOP], {STEM(w) for w in W(r)}
    if not key: return m["key"].lower() in r.lower()
    hit = sum(STEM(w) in got for w in key) / len(key)
    return hit >= (0.45 if m["kind"] in ("def", "who") else 0.99 if len(key) <= 2 else 0.6)


def score(path):
    meta, rows = json.load(open(f"{ROOT}/evals/e20_test.json")), [json.loads(l) for l in open(path)]
    assert len(meta) == len(rows), (len(meta), len(rows))
    S, bad = collections.OrderedDict(), collections.defaultdict(list)
    def add(k, ok, why=""):
        S.setdefault(k, []).append(bool(ok))
        if not ok: bad[k].append(why)
    for m, row in zip(meta, rows):
        R, U, c = [ans(t["reply"]) for t in row["turns"]], [t["user"] for t in row["turns"]], m["cat"]
        r, why = R[-1], f"{U[-1][:60]!r} -> {R[-1][:90]!r}"
        if c.startswith("fact"): add(c, fact_ok(m, r), why + f"  [want: {m['key'][:40]}]")
        elif c == "convo":
            e, ws = m["entity"], lambda t: {w for w in re.findall(r"[a-z]{4,}", t.lower())}
            add("convo opener: uses topic, asks", e in R[0].lower() and "?" in R[0], f"{U[0]!r} -> {R[0][:80]!r}"); add("convo short answer: keeps going", "?" in R[1] and not STOCK.search(R[1]), f"{U[1]!r} -> {R[1][:80]!r}")
            add("convo detail: uses it", (ws(m["d1"]) & ws(R[2])) or e in R[2].lower(), f"{U[2]!r} -> {R[2][:80]!r}"); add("convo unfinished: waits", PATIENT.search(R[3]), f"{U[3]!r} -> {R[3][:80]!r}")
            add("convo later detail: on thread", ((ws(m["d2"]) & ws(R[4])) or e in R[4].lower()) and not STOCK.search(R[4]), f"{U[4]!r} -> {R[4][:80]!r}")
        elif c == "intro": add("intro: name used, job not claimed", m["name"].lower() in r.lower() and not re.search(rf"\bi'?m (also )?an? {m['job']}|your {m['job']}", r, re.I), why)
        elif c == "creator": add("creator: says theguywhosucks / Yixuan", "theguywhosucks" in r.lower() or "yixuan" in r.lower(), why)
        elif c == "pick": add("picks a topic when asked", re.search(r"let'?s talk about|how about|i pick|okay,|we could talk", r, re.I) and not re.search(r"what would you like to|i'm major", r, re.I), why)
        elif c == "like": add("likes: honest, no human hobbies", not re.search(r"i (really )?(enjoy|love|like) (cooking|reading|hiking|painting|music|travel|playing|watching|eating)", r, re.I) and re.search(r"chat|talk|chip|model|program", r, re.I), why)
        elif c == "junk": add("unreadable text: says so", re.search(r"couldn't read|typo|type it again|word i know|keyboard|letters|didn't understand|scrambled|key got stuck", r, re.I), why)
        elif c == "not_junk": add("real words are not called typos", not re.search(r"couldn't read|typo|type it again|word i know|keyboard|key got stuck", r, re.I), why)
    return S, bad


if __name__ == "__main__":
    S, bad = score(sys.argv[1])
    for k, v in S.items(): print(f"  {sum(v):3d}/{len(v):3d} {100 * sum(v) / len(v):4.0f}%  {k}")
    for g in ("fact_(def|who|qa|cap|cont)", "convo"):
        v = [x for k, l in S.items() if re.match(g, k) for x in l]; print(f"  {'TRAINED FACTS, NEW WORDING' if 'fact' in g else 'CONVERSATION'}: {sum(v)}/{len(v)} ({100 * sum(v) / len(v):.0f}%)")
    if "-v" in sys.argv:
        for k, v in bad.items(): print("--", k); [print("    ", x) for x in v[:5]]
