"""Reader and writer for the `.cact` v3 deployment blob (tag 0x05E12A83).

This is the format the released needle2.cact uses and the ESP32 engine
(engine/src/nd_cact.c) reads. Layout, little-endian:

  header   30 x u32 (rope_theta as f32 in the last word)
  codebook codebook_len x f32  = cb2[4] | cb3[8] | cb4[16]  (scaled 1/sqrt(128))
  dir      num_tensors x 44-byte records
           u8 dtype, u8 ndim, u16 pad, u32 shape[4], u64 offset, u64 nbytes,
           u32 group, u32 bits
  blobs    64-byte aligned

Canonical tensor order (positional, no names):
  embedding;
  per layer: norm_in, q_proj, k_proj, v_proj, q_norm, k_norm, gate_proj,
             out_proj, post_norm, attn_gate, pre_hada, d1, d2, d3;
  mhc_a_pre, mhc_a_post, mhc_a_res, mhc_b_pre, mhc_b_post, mhc_b_res,
  mhc_phi_pre, mhc_phi_post, mhc_phi_res;
  per engram site: tables, key_proj, value_proj, taps;
  final_norm; [heads manifest + head triples]; tokenizer (RAW).
"""
from __future__ import annotations

import struct

import numpy as np

from . import cq
from .config import ModelConfig, ENGRAM_CONV_TAPS, CQ_GROUP

TAG_V3 = 0x05E12A83
HDR_WORDS = 30
REC_FMT = "<BBHIIIIQQII"
REC_SIZE = struct.calcsize(REC_FMT)
assert REC_SIZE == 44
ALIGN = 64
FP16, FP32, CQ, RAW = 1, 2, 3, 4

LAYER_SLOTS = ("norm_in", "q_proj", "k_proj", "v_proj", "q_norm", "k_norm",
               "gate_proj", "out_proj", "post_norm", "attn_gate", "pre_hada",
               "d1", "d2", "d3")
MHC_SLOTS = ("mhc_a_pre", "mhc_a_post", "mhc_a_res", "mhc_b_pre", "mhc_b_post",
             "mhc_b_res", "mhc_phi_pre", "mhc_phi_post", "mhc_phi_res")
ENGRAM_SLOTS = ("tables", "key_proj", "value_proj", "taps")


def canon_names(cfg: ModelConfig):
    names = ["embedding"]
    for i in range(cfg.num_layers):
        names += [f"layers.{i}.{s}" for s in LAYER_SLOTS]
    names += list(MHC_SLOTS)
    for s in range(len(cfg.engram_layers)):
        names += [f"engram.{s}.{k}" for k in ENGRAM_SLOTS]
    names.append("final_norm")
    return names


def bits_for(name: str, cfg: ModelConfig) -> int:
    """Deployment width for a CQ tensor ('embedding=4,mhc=4,default=2')."""
    if name == "embedding":
        return cfg.bits_embedding
    if name.startswith("mhc_phi"):
        return cfg.bits_mhc
    return cfg.bits_default


CQ_SUFFIXES = ("q_proj", "k_proj", "v_proj", "gate_proj", "out_proj",
               "tables", "key_proj", "value_proj")


def is_cq(name: str) -> bool:
    return (name == "embedding" or name.startswith("mhc_phi")
            or name.rsplit(".", 1)[-1] in CQ_SUFFIXES)


# ------------------------------------------------------------------ reading

class CactFile:
    def __init__(self, path_or_bytes):
        raw = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) \
            else open(path_or_bytes, "rb").read()
        self.raw = bytes(raw)
        w = struct.unpack_from("<%dI" % HDR_WORDS, raw, 0)
        if w[0] != TAG_V3:
            raise ValueError("not a .cact v3 blob (tag %#x)" % w[0])
        self.h = {
            "num_tensors": w[1], "codebook_len": w[2], "kv_window": w[3],
            "kv_bits": w[4], "vocab_size": w[5], "d_model": w[6],
            "num_heads": w[7], "num_kv_heads": w[8], "num_layers": w[9],
            "head_dim": w[10], "max_seq_len": w[11], "attn_dim": w[12],
            "mhc_lanes": w[13], "engram_slots": w[14], "engram_sub_dim": w[15],
            "engram_conv_taps": w[16], "engram_tables": w[17],
            "engram_dilation": w[18], "num_orders": w[19],
            "orders": tuple(w[20:20 + w[19]]), "num_sites": w[24],
            "sites": tuple(w[25:25 + w[24]]),
            "rope_theta": struct.unpack_from("<f", raw, 29 * 4)[0],
        }
        off = HDR_WORDS * 4
        n_cb = self.h["codebook_len"]
        self.codebook = np.frombuffer(raw[off:off + n_cb * 4], np.float32).copy()
        off += n_cb * 4
        self.records = []
        for _ in range(self.h["num_tensors"]):
            r = struct.unpack_from(REC_FMT, raw, off)
            off += REC_SIZE
            self.records.append({"dtype": r[0], "ndim": r[1],
                                 "shape": tuple(r[3:3 + r[1]]), "offset": r[7],
                                 "nbytes": r[8], "group": r[9], "bits": r[10]})

    def config(self) -> ModelConfig:
        h = self.h
        heads = h["engram_tables"] // max(1, h["num_orders"])
        return ModelConfig(
            vocab_size=h["vocab_size"], d_model=h["d_model"], num_heads=h["num_heads"],
            num_kv_heads=h["num_kv_heads"], num_layers=h["num_layers"],
            max_seq_len=h["max_seq_len"], rope_theta=float(h["rope_theta"]),
            kv_window=h["kv_window"], kv_bits=h["kv_bits"], mhc_lanes=h["mhc_lanes"],
            engram_orders=h["orders"], engram_heads=heads,
            engram_slots=h["engram_slots"], engram_layers=h["sites"])

    def cb(self, bits):
        return {2: self.codebook[0:4], 3: self.codebook[4:12], 4: self.codebook[12:28]}[bits]

    def blob(self, i):
        r = self.records[i]
        return self.raw[r["offset"]:r["offset"] + r["nbytes"]]

    def tensor(self, i) -> np.ndarray | bytes:
        r = self.records[i]
        b = self.blob(i)
        if r["dtype"] == FP16:
            v = np.frombuffer(b, np.float16).astype(np.float32)
            return v.reshape(r["shape"]) if r["shape"] else v
        if r["dtype"] == FP32:
            return np.frombuffer(b, np.float32).reshape(r["shape"]).copy()
        if r["dtype"] == CQ:
            out, in_dim = r["shape"]
            g, bits = r["group"], r["bits"]
            in_pad = (in_dim + g - 1) // g * g
            rb = in_pad * bits // 8
            packed = np.frombuffer(b[:out * rb], np.uint8).reshape(out, rb)
            norms = np.frombuffer(b[out * rb:], np.float16).reshape(out, in_pad // g)
            return cq.cq_unpack(packed, norms, out, in_dim, bits, g, self.cb(bits))
        return b

    def tokenizer_blob(self) -> bytes:
        for i in range(len(self.records) - 1, -1, -1):
            if self.records[i]["dtype"] == RAW:
                return self.blob(i)
        raise ValueError("no tokenizer in blob")

    def named_tensors(self):
        """Canonical name -> dequantised float32 numpy array (model tensors only)."""
        cfg = self.config()
        out = {}
        for i, name in enumerate(canon_names(cfg)):
            out[name] = self.tensor(i)
        return out


# ------------------------------------------------------------------ writing

def _align(n):
    return (n + ALIGN - 1) & ~(ALIGN - 1)


def write_cact(path, cfg: ModelConfig, tensors: dict, tokenizer_blob: bytes) -> dict:
    """tensors: canonical name -> float32 numpy array in deployment layout
    (matrices [out, in]). Returns size information."""
    names = canon_names(cfg)
    entries = []  # (dtype, shape, blob, group, bits)
    for name in names:
        a = np.asarray(tensors[name], np.float32)
        if is_cq(name):
            bits = bits_for(name, cfg)
            packed, norms = cq.cq_pack(a, bits, CQ_GROUP)
            entries.append((CQ, a.shape, packed.tobytes() + norms.tobytes(), CQ_GROUP, bits))
        else:
            entries.append((FP16, a.shape, a.astype(np.float16).tobytes(), 0, 0))
    entries.append((RAW, (), bytes(tokenizer_blob), 0, 0))

    cb = cq.full_codebook(CQ_GROUP)
    orders, heads, sub = cfg.engram_geometry
    orders4 = (list(orders) + [0] * 4)[:4]
    sites4 = (list(cfg.engram_layers) + [0] * 4)[:4]
    header = struct.pack(
        "<29If", TAG_V3, len(entries), len(cb), cfg.kv_window, cfg.kv_bits,
        cfg.vocab_size, cfg.d_model, cfg.num_heads, cfg.num_kv_heads, cfg.num_layers,
        cfg.head_dim, cfg.max_seq_len, cfg.num_heads * cfg.head_dim, cfg.mhc_lanes,
        cfg.engram_slots, sub, ENGRAM_CONV_TAPS, len(orders) * heads, max(orders),
        len(orders), *orders4, len(cfg.engram_layers), *sites4,
        float(cfg.rope_theta))
    assert len(header) == HDR_WORDS * 4
    header += cb.tobytes()

    pos = len(header) + len(entries) * REC_SIZE
    offsets = []
    for e in entries:
        pos = _align(pos)
        offsets.append(pos)
        pos += len(e[2])
    directory = b"".join(
        struct.pack(REC_FMT, dt, len(shape), 0, *(list(shape) + [0, 0, 0, 0])[:4],
                    off, len(blob), g, b)
        for (dt, shape, blob, g, b), off in zip(entries, offsets))
    buf = bytearray(header + directory)
    for (_, _, blob, _, _), off in zip(entries, offsets):
        buf.extend(b"\x00" * (off - len(buf)))
        buf.extend(blob)
    with open(path, "wb") as f:
        f.write(buf)
    return {"path": str(path), "bytes": len(buf), "tensors": len(entries)}
