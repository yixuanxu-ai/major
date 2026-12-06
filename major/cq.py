"""Cactus-Quants (CQ): Hadamard-rotated, unit-normalised, Lloyd-Max codebook
quantisation with one FP16 L2 norm per group of 128 weights.

Bit-exact with cactus-compute/cactus@v2.0.4 needle/model/quantize.py
(cq_quantize, _cq_codebook_np) and export.py (_cq_pack, _pack_lsb), which is
what the ESP32 engine decodes:

    w_group = (codebook[idx] * norm) @ H,   H = Walsh(group) / sqrt(group)

The PyTorch `cq_fake_quant` is the QAT forward: the dequantised weights the
engine will see, with a straight-through gradient.
"""
from __future__ import annotations

import functools

import numpy as np
import torch

CB_BITS = (2, 3, 4)


@functools.lru_cache(maxsize=None)
def lloyd_max_gaussian(bits: int, iters: int = 200, samples: int = 400000, seed: int = 0):
    levels = 1 << bits
    x = np.sort(np.random.RandomState(seed).randn(samples))
    c = x[((np.arange(levels) + 0.5) / levels * samples).astype(int)].astype(np.float64)
    for _ in range(iters):
        bnd = (c[:-1] + c[1:]) / 2.0
        idx = np.searchsorted(bnd, x)
        for k in range(levels):
            m = idx == k
            if m.any():
                c[k] = x[m].mean()
    return np.sort(c)


@functools.lru_cache(maxsize=None)
def codebook_np(bits: int, group: int = 128) -> np.ndarray:
    return (lloyd_max_gaussian(bits) / np.sqrt(group)).astype(np.float32)


@functools.lru_cache(maxsize=None)
def hadamard_np(n: int) -> np.ndarray:
    H = np.array([[1.0]], dtype=np.float32)
    while H.shape[0] < n:
        H = np.block([[H, H], [H, -H]])
    return (H / np.sqrt(n)).astype(np.float32)


def full_codebook(group: int = 128) -> np.ndarray:
    """cb2[4] | cb3[8] | cb4[16], as stored in the .cact header."""
    return np.concatenate([codebook_np(b, group) for b in CB_BITS]).astype(np.float32)


# ----------------------------------------------------------------- numpy pack

def _nearest_idx(x, cb):
    flat = x.reshape(-1)
    pos = np.clip(np.searchsorted(cb, flat), 1, len(cb) - 1)
    left, right = cb[pos - 1], cb[pos]
    idx = np.where(np.abs(flat - left) <= np.abs(flat - right), pos - 1, pos)
    return idx.reshape(x.shape).astype(np.uint8)


def pack_lsb(idx: np.ndarray, bits: int) -> np.ndarray:
    out, in_pad = idx.shape
    g = idx.reshape(out, in_pad // 8, 8).astype(np.uint64)
    word = np.zeros(g.shape[:-1], np.uint64)
    for i in range(8):
        word |= g[..., i] << np.uint64(i * bits)
    packed = np.empty(word.shape + (bits,), np.uint8)
    for b in range(bits):
        packed[..., b] = (word >> np.uint64(8 * b)) & np.uint64(0xFF)
    return packed.reshape(out, in_pad * bits // 8)


def unpack_lsb(packed: np.ndarray, bits: int, in_pad: int) -> np.ndarray:
    out = packed.shape[0]
    chunks = packed.reshape(out, in_pad // 8, bits).astype(np.uint64)
    word = np.zeros(chunks.shape[:-1], np.uint64)
    for b in range(bits):
        word |= chunks[..., b] << np.uint64(8 * b)
    idx = np.empty((out, in_pad // 8, 8), np.uint8)
    mask = np.uint64((1 << bits) - 1)
    for i in range(8):
        idx[..., i] = (word >> np.uint64(i * bits)) & mask
    return idx.reshape(out, in_pad)


def cq_pack(w: np.ndarray, bits: int, group: int = 128):
    """[out, in] float matrix -> (packed indices, fp16 norms).

    Indices come from the same torch code as the QAT forward
    (cq_indices_torch), so the exported weights are exactly the ones the
    model was trained against. (A numpy re-derivation rounds differently on
    ~1 group in 10^4 near-ties.)"""
    idx, norm = cq_indices_torch(torch.from_numpy(np.ascontiguousarray(w, np.float32)), bits, group)
    out = w.shape[0]
    return pack_lsb(idx.reshape(out, -1).numpy().astype(np.uint8), bits), \
        norm.reshape(out, -1).numpy().astype(np.float16)


def cq_unpack(packed, norms, out, in_dim, bits, group=128, codebook=None):
    cb = codebook if codebook is not None else codebook_np(bits, group)
    H = hadamard_np(group)
    in_pad = (in_dim + group - 1) // group * group
    idx = unpack_lsb(packed, bits, in_pad)
    unit = cb[idx].reshape(out, in_pad // group, group)
    rot = unit * norms.reshape(out, in_pad // group, 1).astype(np.float32)
    return (rot @ H).reshape(out, in_pad)[:, :in_dim]


# ------------------------------------------------------------------ torch QAT

# Built once at import, outside any torch.compile trace (building them from
# numpy inside a traced function causes graph breaks).
_CB_T = {(b, g): torch.tensor(codebook_np(b, g)) for b in CB_BITS for g in (128,)}
_BND_T = {k: (v[:-1] + v[1:]) / 2 for k, v in _CB_T.items()}
_H_T = {g: torch.tensor(hadamard_np(g)) for g in (128,)}


def _torch_consts(bits, group, device):
    return (_CB_T[(bits, group)].to(device), _BND_T[(bits, group)].to(device),
            _H_T[group].to(device))


@torch.no_grad()
def cq_indices_torch(w: torch.Tensor, bits: int, group: int = 128):
    """Codebook indices (..., ngroups, group) and fp16-rounded group norms
    (..., ngroups, 1) for groups along the last axis."""
    _, bnd, H = _torch_consts(bits, group, w.device)
    D = w.shape[-1]
    pad = (-D) % group
    wf = w.float()
    if pad:
        wf = torch.nn.functional.pad(wf, (0, pad))
    g = wf.reshape(*wf.shape[:-1], -1, group)
    rot = g @ H
    norm = torch.sqrt((rot * rot).sum(-1, keepdim=True))
    unit = rot / norm.clamp_min(1e-12)
    # Nearest codebook entry; ties go to the lower entry, like _nearest_idx.
    return torch.bucketize(unit, bnd, right=False), norm.half().float()


@torch.no_grad()
def cq_quantize_torch(w: torch.Tensor, bits: int, group: int = 128) -> torch.Tensor:
    """Dequantised CQ weights, quantising groups along the last axis."""
    cb, _, H = _torch_consts(bits, group, w.device)
    D = w.shape[-1]
    pad = (-D) % group
    idx, norm = cq_indices_torch(w, bits, group)
    wf_shape = list(w.shape[:-1]) + [D + pad]
    deq = (cb[idx] * norm) @ H
    deq = deq.reshape(wf_shape)
    if pad:
        deq = deq[..., :D]
    return deq.to(w.dtype)


def cq_fake_quant(w: torch.Tensor, bits: int, mix=1.0, group: int = 128):
    """QAT forward: w + mix * (Q(w) - w), straight-through gradient.

    `mix` is a float (0 = off, 1 = exact deployed weights) or a 0-d tensor
    (used during the QAT ramp so torch.compile does not recompile per value)."""
    if isinstance(mix, torch.Tensor):
        q = cq_quantize_torch(w.detach(), bits, group)
        return w + (mix.to(w.dtype) * (q - w.detach())).detach()
    if mix <= 0.0:
        return w
    q = cq_quantize_torch(w.detach(), bits, group)
    return w + (mix * (q - w.detach())).detach() if mix < 1.0 else w + (q - w).detach()


def int8_fake_quant_lastdim(x: torch.Tensor) -> torch.Tensor:
    """Symmetric int8 per vector (last axis) with STE: the engine's KV cache."""
    s = x.detach().abs().amax(-1, keepdim=True) / 127.0
    s = torch.where(s > 0, s, torch.ones_like(s))
    q = torch.clamp(torch.round(x.detach() / s), -127, 127) * s
    return x + (q - x).detach()
