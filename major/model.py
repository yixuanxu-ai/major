"""PyTorch implementation of the Needle 2 Simple Attention Network.

Op-for-op port of cactus-compute/cactus@v2.0.4 needle/model/architecture.py,
in the tensor layout of the .cact v3 export (matrices [out, in]), so a
checkpoint maps 1:1 onto the ESP32 engine (engine/src/nd_model.c).

Per layer, over `mhc_lanes` residual lanes X (B, T, n, d):
    nx    = rms_unit(flatten(X))
    hpre  = sigmoid(a_pre * nx@phi_pre^T + b_pre + pre_off)
    u     = sum_j hpre_j X_j
    y     = block(u) - u
    hpost = 2 sigmoid(a_post * nx@phi_post^T + b_post + post_off)
    hres  = sinkhorn(a_res * nx@phi_res^T + b_res)
    X'    = hres @ X + hpost * y
block(u) = [engram inject] -> u + sigmoid(g) * ZCRMS(attn(ZCRMS(u)))
           -> + HadamardMLP(ZCRMS(.))

QAT: `quant` in [0, 1] mixes in the CQ-dequantised weights with a
straight-through gradient (0 = full precision, 1 = exactly the deployed
weights). With quant == 1 the KV cache is int8 and the FP16 tensors are
rounded to FP16, as in the engine.
"""
from __future__ import annotations

import math

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.checkpoint import checkpoint

from . import cq
from .config import ModelConfig, ENGRAM_CONV_TAPS

EPS = 1e-6
EG_SEED = 0x9E3779B9
EG_PRIME = 0x01000193
M32 = 0xFFFFFFFF


def rms_unit(x):
    xf = x.float()
    return xf * torch.rsqrt(xf.pow(2).mean(-1, keepdim=True) + EPS)


def q_on(quant) -> bool:
    """QAT active? `quant` is a float in [0, 1] or a 0-d mixing tensor."""
    return isinstance(quant, torch.Tensor) or quant > 0


def q_full(quant) -> bool:
    """Exactly the deployed numerics (FP16 small tensors, int8 KV)?"""
    return (not isinstance(quant, torch.Tensor)) and quant >= 1.0


def _f16(p, quant):
    """FP16 rounding of a deployed FP16 tensor (STE), when fully quantised."""
    if q_full(quant):
        return p + (p.detach().half().float() - p.detach())
    return p


def zcrms(x, scale, quant=0.0):
    return (1.0 + _f16(scale, quant)) * rms_unit(x)


def hadamard_matrix(n, device=None):
    return torch.tensor(cq.hadamard_np(n), device=device)


def sinkhorn(logits, iters=20):
    log_k = logits.float()
    for _ in range(iters):
        log_k = log_k - torch.logsumexp(log_k, dim=-1, keepdim=True)
        log_k = log_k - torch.logsumexp(log_k, dim=-2, keepdim=True)
    return log_k.exp()


def rope_tables(head_dim, T, theta, device, offset=0):
    inv = 1.0 / (theta ** (torch.arange(0, head_dim, 2, device=device, dtype=torch.float32) / head_dim))
    t = torch.arange(offset, offset + T, device=device, dtype=torch.float32)
    ang = torch.outer(t, inv)
    return ang.cos(), ang.sin()


def apply_rope(x, cos, sin):
    half = x.shape[-1] // 2
    x1, x2 = x[..., :half], x[..., half:]
    return torch.cat([x1 * cos - x2 * sin, x2 * cos + x1 * sin], dim=-1)


def engram_indices(tokens, orders, heads, slots):
    """(B, T) int64 -> (B, T, len(orders)*heads) slot indices (uint32 hash)."""
    u = tokens.long() & M32
    B, T = u.shape
    cols = []
    for oi, order in enumerate(orders):
        for h in range(heads):
            seed = (EG_SEED * (oi * heads + h + 1)) & M32
            acc = torch.full_like(u, seed)
            for j in range(order):
                shifted = F.pad(u, (j, 0))[:, :T] if j else u
                acc = ((acc ^ shifted) * EG_PRIME) & M32
            acc = acc ^ (acc >> 15)
            cols.append(acc % slots)
    return torch.stack(cols, dim=-1)


def offset_ok(seg, offset):
    """(B, T) float: position t may see t-offset (same segment, t >= offset)."""
    B, T = seg.shape
    if offset >= T:
        return torch.zeros_like(seg, dtype=torch.float32)
    prev = F.pad(seg, (offset, 0), value=-1)[:, :T] if offset else seg
    return ((prev == seg) & (seg > 0)).float()


def build_mask(seg, window):
    """Bool attention mask (B, 1, T, T): causal, same segment, within window."""
    B, T = seg.shape
    pos = torch.arange(T, device=seg.device)
    causal = pos[:, None] >= pos[None, :]
    if window:
        causal = causal & ((pos[:, None] - pos[None, :]) < window)
    same = (seg[:, :, None] == seg[:, None, :]) & (seg[:, :, None] > 0)
    # Every query may see itself, so padding rows (seg 0) never go all -inf.
    eye = torch.eye(T, dtype=torch.bool, device=seg.device)[None]
    return ((same & causal[None]) | eye)[:, None]


class Linear(nn.Module):
    """Bias-free linear with weight in [out, in] (deployment layout)."""

    def __init__(self, d_in, d_out, std, bits):
        super().__init__()
        self.weight = nn.Parameter(torch.randn(d_out, d_in) * std)
        self.bits = bits

    def w(self, quant):
        return cq.cq_fake_quant(self.weight, self.bits, quant) if q_on(quant) else self.weight

    def forward(self, x, quant=0.0):
        return F.linear(x, self.w(quant).to(x.dtype))


class Block(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        d, hd = cfg.d_model, cfg.head_dim
        attn = cfg.num_heads * hd
        b = cfg.bits_default
        res_std = 0.02 / math.sqrt(2 * cfg.num_layers)
        self.cfg = cfg
        self.norm_in = nn.Parameter(torch.zeros(d))
        self.q_proj = Linear(d, attn, 0.02, b)
        self.k_proj = Linear(d, cfg.kv_dim, 0.02, b)
        self.v_proj = Linear(d, cfg.kv_dim, 0.02, b)
        self.q_norm = nn.Parameter(torch.zeros(hd))
        self.k_norm = nn.Parameter(torch.zeros(hd))
        self.gate_proj = Linear(d, attn, 0.02, b)
        self.out_proj = Linear(attn, d, res_std, b)
        self.post_norm = nn.Parameter(torch.zeros(d))
        self.attn_gate = nn.Parameter(torch.zeros(1))
        self.pre_hada = nn.Parameter(torch.zeros(d))
        n = 1 << (d - 1).bit_length()
        self.hada_n = n
        self.d1 = nn.Parameter(torch.ones(n))
        self.d2 = nn.Parameter(torch.ones(n))
        self.d3 = nn.Parameter(torch.full((n,), 0.02))
        self.register_buffer("H", hadamard_matrix(n), persistent=False)
        self.kv8 = False  # int8 KV regardless of `quant` (engine parity)

    def attention(self, x, mask, rope, quant):
        cfg = self.cfg
        B, T, _ = x.shape
        H, KV, hd = cfg.num_heads, cfg.num_kv_heads, cfg.head_dim
        q = self.q_proj(x, quant).view(B, T, H, hd).transpose(1, 2)
        k = self.k_proj(x, quant).view(B, T, KV, hd).transpose(1, 2)
        v = self.v_proj(x, quant).view(B, T, KV, hd).transpose(1, 2)
        q = zcrms(q, self.q_norm, quant)
        k = zcrms(k, self.k_norm, quant)
        cos, sin = rope
        q, k = apply_rope(q, cos, sin), apply_rope(k, cos, sin)
        v = v.float()
        if q_full(quant) or self.kv8:
            k, v = cq.int8_fake_quant_lastdim(k), cq.int8_fake_quant_lastdim(v)
        dt = x.dtype
        if mask is None:
            out = F.scaled_dot_product_attention(q.to(dt), k.to(dt), v.to(dt),
                                                 is_causal=True, enable_gqa=True)
        else:
            out = F.scaled_dot_product_attention(q.to(dt), k.to(dt), v.to(dt),
                                                 attn_mask=mask, enable_gqa=True)
        out = out.transpose(1, 2).reshape(B, T, H * hd)
        out = out * torch.sigmoid(self.gate_proj(x, quant))
        return self.out_proj(out, quant)

    def mlp(self, x, quant):
        d, n = self.cfg.d_model, self.hada_n
        z = F.pad(x, (0, n - d)) if n > d else x
        Hm = self.H.to(z.dtype)
        z = (_f16(self.d1, quant).to(z.dtype) * z) @ Hm
        z = F.silu(_f16(self.d2, quant).to(z.dtype) * z) @ Hm
        return (_f16(self.d3, quant).to(z.dtype) * z)[..., :d]

    def forward(self, u, mask, rope, quant, engram_kv=None, dtype=torch.float32):
        if engram_kv is not None:
            ek, ev = engram_kv
            alpha = torch.sigmoid((rms_unit(u) * rms_unit(ek)).sum(-1, keepdim=True)
                                  / math.sqrt(self.cfg.d_model))
            u = u + alpha * ev.float()
        t = zcrms(u, self.norm_in, quant).to(dtype)
        t = self.attention(t, mask, rope, quant)
        t = zcrms(t, self.post_norm, quant)
        u = u + torch.sigmoid(_f16(self.attn_gate, quant)) * t
        t = zcrms(u, self.pre_hada, quant).to(dtype)
        return u + self.mlp(t, quant).float()


class Engram(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        orders, heads, sub = cfg.engram_geometry
        nt = len(orders) * heads
        d = cfg.d_model
        self.cfg, self.nt, self.sub = cfg, nt, sub
        self.dil = max(orders)
        self.tables = nn.Parameter(torch.randn(nt, cfg.engram_slots, sub) * 0.02)
        self.key_proj = Linear(nt * sub, d, 0.02, cfg.bits_default)
        self.value_proj = Linear(nt * sub, d, 0.02 / math.sqrt(2 * cfg.num_layers),
                                 cfg.bits_default)
        taps = torch.zeros(ENGRAM_CONV_TAPS, d)
        taps[0] = 1.0
        self.taps = nn.Parameter(taps)

    def forward(self, idx, ngram_ok, tap_ok, quant, dtype):
        B, T, nt = idx.shape
        rows = self.tables[torch.arange(nt, device=idx.device), idx]  # (B,T,nt,sub)
        if q_on(quant):
            # Each table row is one CQ group, so quantising only the gathered
            # rows equals quantising the whole table.
            rows = cq.cq_fake_quant(rows, self.cfg.bits_default, quant)
        e = (rows * ngram_ok[..., None]).reshape(B, T, nt * self.sub).to(dtype)
        k = self.key_proj(e, quant).float()
        v = self.value_proj(e, quant).float()
        taps = _f16(self.taps, quant)
        acc = 0
        for j in range(ENGRAM_CONV_TAPS):
            s = j * self.dil
            sv = F.pad(v, (0, 0, s, 0))[:, :T] if s else v
            acc = acc + taps[j] * sv * tap_ok[j][..., None]
        return k, acc


class Major(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.cfg = cfg
        L, n, d = cfg.num_layers, cfg.mhc_lanes, cfg.d_model
        nC = n * d
        self.embedding = nn.Parameter(torch.randn(cfg.vocab_size, d) * 0.02)
        self.layers = nn.ModuleList(Block(cfg) for _ in range(L))
        self.engram = nn.ModuleList(Engram(cfg) for _ in cfg.engram_layers)
        self.final_norm = nn.Parameter(torch.zeros(d))
        # mHC, stored in the export layout: phi rows are [out, in=nC].
        self.mhc_phi_pre = nn.Parameter(torch.randn(L, n, nC) * 0.02)
        self.mhc_phi_post = nn.Parameter(torch.randn(L, n, nC) * 0.02)
        self.mhc_phi_res = nn.Parameter(torch.randn(L, n * n, nC) * 0.02)
        self.mhc_b_pre = nn.Parameter(torch.zeros(L, n))
        self.mhc_b_post = nn.Parameter(torch.zeros(L, n))
        self.mhc_b_res = nn.Parameter(4.0 * torch.eye(n).expand(L, n, n).clone())
        self.mhc_a_pre = nn.Parameter(torch.full((L,), 0.01))
        self.mhc_a_post = nn.Parameter(torch.full((L,), 0.01))
        self.mhc_a_res = nn.Parameter(torch.full((L,), 0.01))
        lane = torch.eye(n)[torch.arange(L) % n]
        self.register_buffer("pre_off", 8 * lane - 4, persistent=False)
        self.register_buffer("post_off", -4 * (1 - lane), persistent=False)
        self.site_of = {layer: s for s, layer in enumerate(cfg.engram_layers)}
        self.grad_checkpoint = False

    def set_kv8(self, on: bool):
        for b in self.layers:
            b.kv8 = on

    # ---------------------------------------------------------------- params
    def emb_weight(self, quant):
        if q_on(quant):
            return cq.cq_fake_quant(self.embedding, self.cfg.bits_embedding, quant)
        return self.embedding

    def num_params(self):
        return sum(p.numel() for p in self.parameters())

    # --------------------------------------------------------------- forward
    def _layer(self, i, X, mask, rope, quant, eg, dtype, phis):
        cfg = self.cfg
        n = cfg.mhc_lanes
        B, T, _, d = X.shape
        phi_pre, phi_post, phi_res = phis
        nx = rms_unit(X.reshape(B, T, n * d))
        a_pre, a_post, a_res = (_f16(p, quant)[i] for p in
                                (self.mhc_a_pre, self.mhc_a_post, self.mhc_a_res))
        b_pre, b_post, b_res = (_f16(p, quant)[i] for p in
                                (self.mhc_b_pre, self.mhc_b_post, self.mhc_b_res))
        hpre = torch.sigmoid(a_pre * (nx @ phi_pre[i].T) + b_pre + self.pre_off[i])
        u = torch.einsum("btn,btnc->btc", hpre, X)
        ekv = eg[self.site_of[i]] if (eg is not None and i in self.site_of) else None
        y = self.layers[i](u, mask, rope, quant, ekv, dtype) - u
        hpost = 2 * torch.sigmoid(a_post * (nx @ phi_post[i].T) + b_post + self.post_off[i])
        res = (nx @ phi_res[i].T).reshape(B, T, n, n)
        hres = sinkhorn(a_res * res + b_res, cfg.sinkhorn_iters)
        return torch.einsum("btij,btjc->btic", hres, X) + hpost[..., None] * y[:, :, None, :]

    def hidden(self, tokens, seg=None, quant=0.0, dtype=torch.float32, mask="auto"):
        """Final normalised hidden state (B, T, d), float32.

        mask: "auto" decides from `seg` (eager use); a (B,1,T,T) bool tensor
        or None (plain causal) is used as given (the compiled training path)."""
        cfg = self.cfg
        B, T = tokens.shape
        dev = tokens.device
        if seg is None:
            seg = torch.ones_like(tokens)
        if isinstance(mask, str):
            need_mask = bool((seg != seg[:, :1]).any()) or bool((seg <= 0).any()) \
                or (cfg.kv_window and T > cfg.kv_window)
            mask = build_mask(seg, cfg.kv_window) if need_mask else None

        E = self.emb_weight(quant)
        x = E[tokens].float() * math.sqrt(cfg.d_model)
        rope = rope_tables(cfg.head_dim, T, cfg.rope_theta, dev)

        eg = None
        if len(self.engram):
            orders, heads, _ = cfg.engram_geometry
            idx = engram_indices(tokens, orders, heads, cfg.engram_slots)
            ngram_ok = torch.stack([offset_ok(seg, o - 1) for o in orders for _ in range(heads)], -1)
            dil = max(orders)
            tap_ok = [offset_ok(seg, j * dil) for j in range(ENGRAM_CONV_TAPS)]
            eg = [e(idx, ngram_ok, tap_ok, quant, dtype) for e in self.engram]

        def phi(p):
            return cq.cq_fake_quant(p, cfg.bits_mhc, quant) if q_on(quant) else p
        phis = (phi(self.mhc_phi_pre), phi(self.mhc_phi_post), phi(self.mhc_phi_res))

        X = x[:, :, None, :].expand(B, T, cfg.mhc_lanes, cfg.d_model).contiguous()
        for i in range(cfg.num_layers):
            if self.grad_checkpoint and self.training:
                X = checkpoint(self._layer, i, X, mask, rope, quant, eg, dtype, phis,
                               use_reentrant=False)
            else:
                X = self._layer(i, X, mask, rope, quant, eg, dtype, phis)
        h = X.mean(2)
        return zcrms(h, self.final_norm, quant)

    def logits(self, h, quant=0.0):
        return h.float() @ self.emb_weight(quant).float().T

    def forward(self, tokens, seg=None, quant=0.0, dtype=torch.float32):
        return self.logits(self.hidden(tokens, seg, quant, dtype), quant)

    def loss(self, tokens, targets, seg=None, quant=0.0, dtype=torch.float32,
             loss_mask=None, chunk=4096, mask="auto", reduction="mean"):
        """Next-token cross-entropy, computed in row chunks to bound the
        (tokens x vocab) logits memory. Targets < 0 are ignored.
        reduction="sum" returns (sum, count)."""
        h = self.hidden(tokens, seg, quant, dtype, mask).reshape(-1, self.cfg.d_model)
        tgt = targets.reshape(-1)
        if loss_mask is not None:
            tgt = torch.where(loss_mask.reshape(-1) > 0, tgt, torch.full_like(tgt, -1))
        E = self.emb_weight(quant).to(dtype)
        total = h.new_zeros((), dtype=torch.float32)
        count = (tgt >= 0).sum().clamp_min(1)
        for s in range(0, h.shape[0], chunk):
            lg = (h[s:s + chunk].to(dtype) @ E.T).float()
            total = total + F.cross_entropy(lg, tgt[s:s + chunk], ignore_index=-1,
                                            reduction="sum")
        if reduction == "sum":
            return total, (tgt >= 0).sum()
        return total / count

    # ---------------------------------------------------------- import/export
    def export_tensors(self) -> dict:
        """Canonical .cact name -> float32 numpy array (deployment layout)."""
        cfg = self.cfg
        L, n = cfg.num_layers, cfg.mhc_lanes
        g = lambda p: p.detach().float().cpu().numpy()
        out = {"embedding": g(self.embedding)}
        for i, b in enumerate(self.layers):
            p = f"layers.{i}."
            out.update({
                p + "norm_in": g(b.norm_in), p + "q_proj": g(b.q_proj.weight),
                p + "k_proj": g(b.k_proj.weight), p + "v_proj": g(b.v_proj.weight),
                p + "q_norm": g(b.q_norm), p + "k_norm": g(b.k_norm),
                p + "gate_proj": g(b.gate_proj.weight), p + "out_proj": g(b.out_proj.weight),
                p + "post_norm": g(b.post_norm), p + "attn_gate": g(b.attn_gate),
                p + "pre_hada": g(b.pre_hada), p + "d1": g(b.d1), p + "d2": g(b.d2),
                p + "d3": g(b.d3)})
        for k in ("mhc_a_pre", "mhc_a_post", "mhc_a_res", "mhc_b_pre", "mhc_b_post",
                  "mhc_b_res"):
            out[k] = g(getattr(self, k))
        out["mhc_phi_pre"] = g(self.mhc_phi_pre).reshape(L * n, -1)
        out["mhc_phi_post"] = g(self.mhc_phi_post).reshape(L * n, -1)
        out["mhc_phi_res"] = g(self.mhc_phi_res).reshape(L * n * n, -1)
        for s, e in enumerate(self.engram):
            out[f"engram.{s}.tables"] = g(e.tables).reshape(-1, e.sub)
            out[f"engram.{s}.key_proj"] = g(e.key_proj.weight)
            out[f"engram.{s}.value_proj"] = g(e.value_proj.weight)
            out[f"engram.{s}.taps"] = g(e.taps)
        out["final_norm"] = g(self.final_norm)
        return out

    @torch.no_grad()
    def load_tensors(self, t: dict):
        """Inverse of export_tensors (e.g. dequantised tensors from a .cact)."""
        cfg = self.cfg
        L, n = cfg.num_layers, cfg.mhc_lanes

        def s(p, a):
            p.copy_(torch.as_tensor(np.asarray(a, np.float32)).reshape(p.shape))
        s(self.embedding, t["embedding"])
        for i, b in enumerate(self.layers):
            p = f"layers.{i}."
            for name, par in (("norm_in", b.norm_in), ("q_proj", b.q_proj.weight),
                              ("k_proj", b.k_proj.weight), ("v_proj", b.v_proj.weight),
                              ("q_norm", b.q_norm), ("k_norm", b.k_norm),
                              ("gate_proj", b.gate_proj.weight),
                              ("out_proj", b.out_proj.weight), ("post_norm", b.post_norm),
                              ("attn_gate", b.attn_gate), ("pre_hada", b.pre_hada),
                              ("d1", b.d1), ("d2", b.d2), ("d3", b.d3)):
                s(par, t[p + name])
        for k in ("mhc_a_pre", "mhc_a_post", "mhc_a_res", "mhc_b_pre", "mhc_b_post",
                  "mhc_b_res", "mhc_phi_pre", "mhc_phi_post", "mhc_phi_res"):
            s(getattr(self, k), t[k])
        for si, e in enumerate(self.engram):
            for k in ("tables", "taps"):
                s(getattr(e, k), t[f"engram.{si}.{k}"])
            s(e.key_proj.weight, t[f"engram.{si}.key_proj"])
            s(e.value_proj.weight, t[f"engram.{si}.value_proj"])
        s(self.final_norm, t["final_norm"])
