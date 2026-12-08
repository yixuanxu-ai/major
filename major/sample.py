"""Chat generation in PyTorch, mirroring the engine's chat mode
(engine/src/nd_chat.c) step for step: same prompt encoding, repetition
penalty, top-k ordering, float32 softmax, nucleus cut and xorshift32 draws.
Given matching logits it picks the same tokens as the engine.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import torch

from .tokenizer import EOS_ID, IM_END_ID, IM_START_ID, Tokenizer

FIRST_TEXT_ID = 14
STOP = (IM_END_ID, EOS_ID, IM_START_ID)


@dataclass
class SampleParams:
    temperature: float = 0.7
    top_p: float = 0.9
    top_k: int = 40
    rep_penalty: float = 1.15
    rep_window: int = 64
    max_new: int = 96
    seed: int = 1234567
    calc: bool = False           # the calculator: only for models trained with it


def xorshift32(s: int) -> int:
    s ^= (s << 13) & 0xFFFFFFFF
    s ^= s >> 17
    s ^= (s << 5) & 0xFFFFFFFF
    return s & 0xFFFFFFFF


MATHS = re.compile(r"^(?:\u2581)?(?:x|[0-9+\-*/=.,]*[0-9+\-*/=][0-9+\-*/=.,]*)$")


def maths_ids(tok: Tokenizer) -> frozenset:
    """Digits and maths signs: they repeat in any sum, so they never get a repetition penalty (is_maths in nd_chat.c)."""
    return frozenset(i for i in range(FIRST_TEXT_ID, tok.vocab_size) if MATHS.match(tok.sp.IdToPiece(i)))


def _calc_num(s: str):
    """The number at the end of s -> (what is before it, its value in hundredths), or None."""
    b = len(s)
    while b and s[b - 1] in "0123456789.":
        b -= 1
    if not re.fullmatch(r"[0-9]{1,9}(\.[0-9]{1,2})?", s[b:]):
        return None
    w, _, f = s[b:].partition(".")
    v = int(w) * 100 + int((f + "00")[:2])
    if b and s[b - 1] == "-" and (b == 1 or s[b - 2] in " \n"):
        return s[:b - 1], -v
    return s[:b], v


def calc(text: str) -> str:
    """The calculator (engine/include/nd_calc.h, same steps): text ending in "<number> <sign> <number> =" -> " result", otherwise ""."""
    s = text[-64:]
    n = _calc_num(s[:-1].rstrip(" ")) if s.endswith("=") else None
    if not n:
        return ""
    s, b = n[0].rstrip(" "), n[1]
    if not s or s[-1] not in "+-x*/":
        return ""
    op, n = s[-1], _calc_num(s[:-1].rstrip(" "))
    if not n:
        return ""
    s, a = n[0].rstrip(" "), n[1]
    if s and s[-1] in "0123456789+-x*/=.,":                    # part of a longer sum: leave it alone
        return ""
    div = lambda x, y: (-1 if (x < 0) != (y < 0) else 1) * ((abs(x) + abs(y) // 2) // abs(y))
    if op == "+":
        r = a + b
    elif op == "-":
        r = a - b
    elif op == "/":
        if b == 0:
            return " undefined"
        r = div(a * 100, b)
    elif a % 100 == 0 and b % 100 == 0:
        r = a * b // 100
    elif max(abs(a), abs(b)) > 3000000000:
        return ""
    else:
        r = div(a * b, 100)
    w, c = divmod(abs(r), 100)
    return " " + ("-" if r < 0 else "") + str(w) + (f".{c:02d}".rstrip("0") if c else "")


def said(text: str, res: str) -> bool:
    """The answer has just repeated the calculator's last result, and another digit would spoil it (nd_calc_said)."""
    r = res.lstrip(" -")
    if not re.fullmatch("[0-9]+", r) or len(text) <= len(r) or "Answer:" not in text or re.search(rf"(?<![0-9.]){r}[0-9]", text):
        return False
    return bool(re.search(rf"(?<![0-9.]){r}\Z", text)) and text.index("Answer:") + len(r) <= len(text)


def next_id(s: "Sampler", tok: Tokenizer, logits, reply: list, queue: list) -> int:
    """The calculator's next digit if it is writing a result, otherwise a sampled token. Appends to nothing; `queue` belongs to the reply."""
    if not reply:
        s.last = ""
    if not queue and (s.after_calc or s.last and said(tok.decode(reply), s.last)):      # its result is complete: no more digits
        logits = logits.copy()
        logits[[i for i in range(FIRST_TEXT_ID, len(logits)) if tok.sp.IdToPiece(i)[0] in "0123456789"]] = -1e30
        s.after_calc = False
    if not queue and s.p.calc and reply and tok.sp.IdToPiece(reply[-1]).endswith("="):
        r = calc(tok.decode(reply))
        if r:
            queue += _encode_no_dummy(tok, r)
            s.last = r
    if not queue:
        return s.sample(logits)
    s.after_calc = len(queue) == 1
    return queue.pop(0)


def uncomma(text: str) -> str:
    """"1,250" -> "1250" (nd_calc_uncomma)"""
    return re.sub(r"(?<=[0-9]),(?=[0-9]{3}(?![0-9]))", "", text)


class Sampler:
    def __init__(self, p: SampleParams, exempt=frozenset()):
        self.p = p
        self.exempt = exempt
        self.rng = p.seed or 1
        self.hist: list[int] = []
        self.after_calc = False
        self.last = ""                                      # the calculator's last result in this reply

    def sample(self, logits: np.ndarray) -> int:
        p = self.p
        lg = logits.astype(np.float32).copy()
        if p.rep_penalty != 1.0 and self.hist:
            seen = set()
            for tid in reversed(self.hist[-p.rep_window:]):
                if tid < FIRST_TEXT_ID or tid >= len(lg) or tid in seen or tid in self.exempt:
                    continue
                seen.add(tid)
                v = lg[tid]
                lg[tid] = v / np.float32(p.rep_penalty) if v > 0 else v * np.float32(p.rep_penalty)
        best = int(np.argmax(lg))                           # first max = lowest id
        if p.temperature <= 0 or best in self.exempt:       # digits and maths signs are never sampled
            return best
        k = min(p.top_k or 64, 64)
        order = np.lexsort((np.arange(len(lg)), -lg))[:k]   # desc value, then id
        topv = lg[order]
        inv_t = np.float32(1.0 / np.float32(p.temperature))
        prob = np.exp((topv - topv[0]) * inv_t).astype(np.float32)
        total = np.float32(0)
        for x in prob:
            total = np.float32(total + x)
        keep, acc = len(prob), np.float32(0)
        for i, x in enumerate(prob):
            acc = np.float32(acc + x)
            if acc >= np.float32(p.top_p) * total:
                keep = i + 1
                break
        ks = np.float32(0)
        for x in prob[:keep]:
            ks = np.float32(ks + x)
        self.rng = xorshift32(self.rng)
        r = np.float32(self.rng >> 8) * np.float32(1.0 / 16777216.0) * ks
        acc = np.float32(0)
        for i in range(keep):
            acc = np.float32(acc + prob[i])
            if r < acc:
                return int(order[i])
        return int(order[keep - 1])


@torch.no_grad()
def chat(model, tok: Tokenizer, turns_user: list[str], params: SampleParams,
         quant=0.0, device="cpu", dtype=torch.float32):
    """Run a multi-turn conversation; returns list of (reply_text, reply_ids).
    Recomputes the full sequence each step (exact, simple; fine for evals)."""
    model.eval()
    if quant >= 1.0:
        model.set_kv8(True)
    s = Sampler(params, maths_ids(tok))
    ids: list[int] = []
    out = []
    for t, user in enumerate(turns_user):
        user = uncomma(user) if params.calc else user
        s.after_calc = False
        text = ("\n" if t else "") + f"<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n"
        if t:
            ids.append(IM_END_ID)
            s.hist.append(IM_END_ID)
            # Continuations are encoded without the dummy prefix, like the engine.
            new = tok.sp.Encode(text, out_type=int, add_dummy_prefix=False) \
                if _supports_kw(tok) else _encode_no_dummy(tok, text)
        else:
            new = tok.encode(text)
        ids += new
        s.hist += new
        reply, queue = [], []
        for _ in range(params.max_new):
            x = torch.tensor([ids], device=device)
            logits = model(x, quant=quant, dtype=dtype)[0, -1].float().cpu().numpy()
            nid = next_id(s, tok, logits, reply, queue)
            if nid in STOP:
                break
            reply.append(nid)
            ids.append(nid)
            s.hist.append(nid)
        out.append((tok.decode(reply), reply))
    model.set_kv8(False)
    return out


def _supports_kw(tok) -> bool:
    try:
        tok.sp.Encode("a", out_type=int, add_dummy_prefix=False)
        return True
    except TypeError:
        return False


def _encode_no_dummy(tok, text):
    ids = tok.encode("a" + text)
    # Fallback: strip the encoding of a sentinel prefix.
    return ids[len(tok.encode("a")):]
