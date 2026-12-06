"""Chat generation in PyTorch, mirroring the engine's chat mode
(engine/src/nd_chat.c) step for step: same prompt encoding, repetition
penalty, top-k ordering, float32 softmax, nucleus cut and xorshift32 draws.
Given matching logits it picks the same tokens as the engine.
"""
from __future__ import annotations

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


def xorshift32(s: int) -> int:
    s ^= (s << 13) & 0xFFFFFFFF
    s ^= s >> 17
    s ^= (s << 5) & 0xFFFFFFFF
    return s & 0xFFFFFFFF


class Sampler:
    def __init__(self, p: SampleParams):
        self.p = p
        self.rng = p.seed or 1
        self.hist: list[int] = []

    def sample(self, logits: np.ndarray) -> int:
        p = self.p
        lg = logits.astype(np.float32).copy()
        if p.rep_penalty != 1.0 and self.hist:
            seen = set()
            for tid in reversed(self.hist[-p.rep_window:]):
                if tid < FIRST_TEXT_ID or tid >= len(lg) or tid in seen:
                    continue
                seen.add(tid)
                v = lg[tid]
                lg[tid] = v / np.float32(p.rep_penalty) if v > 0 else v * np.float32(p.rep_penalty)
        if p.temperature <= 0:
            return int(np.argmax(lg))                       # first max = lowest id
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
    s = Sampler(params)
    ids: list[int] = []
    out = []
    for t, user in enumerate(turns_user):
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
        reply = []
        for _ in range(params.max_new):
            x = torch.tensor([ids], device=device)
            logits = model(x, quant=quant, dtype=dtype)[0, -1].float().cpu().numpy()
            nid = s.sample(logits)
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
