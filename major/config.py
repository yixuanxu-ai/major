"""Model configuration for `major`: the Needle 2 Simple Attention Network.

Defaults are the released Needle 2 geometry, taken from
Cactus-Compute/needle2 config.json and the needle2.cact v3 header, and
cross-checked against cactus-compute/cactus@v2.0.4 needle/model/architecture.py.
"""
from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass, field

ENGRAM_SUB_DIM = 128
ENGRAM_CONV_TAPS = 4
CQ_GROUP = 128


@dataclass
class ModelConfig:
    vocab_size: int = 8192
    d_model: int = 512
    num_heads: int = 8
    num_kv_heads: int = 4
    num_layers: int = 27
    max_seq_len: int = 2048
    rope_theta: float = 100000.0
    kv_window: int = 256          # sliding window the model trains and runs with
    kv_bits: int = 8
    mhc_lanes: int = 4
    engram_orders: tuple = (2, 3)
    engram_heads: int = 0         # 0 -> d_model // (len(orders) * 128)
    engram_slots: int = 8192
    engram_layers: tuple = (2, 15)
    sinkhorn_iters: int = 20
    # Deployment bit widths (Needle 2: "embedding=4,mhc=4,default=2").
    bits_embedding: int = 4
    bits_mhc: int = 4
    bits_default: int = 2

    def __post_init__(self):
        self.engram_orders = tuple(self.engram_orders)
        self.engram_layers = tuple(self.engram_layers)

    @property
    def head_dim(self) -> int:
        return self.d_model // self.num_heads

    @property
    def kv_dim(self) -> int:
        return self.num_kv_heads * self.head_dim

    @property
    def engram_geometry(self):
        orders = self.engram_orders
        heads = self.engram_heads or max(1, self.d_model // (len(orders) * ENGRAM_SUB_DIM))
        sub_dim = self.d_model // (len(orders) * heads)
        return orders, heads, sub_dim

    @property
    def engram_tables(self) -> int:
        orders, heads, _ = self.engram_geometry
        return len(orders) * heads

    def to_dict(self):
        d = dataclasses.asdict(self)
        d["engram_orders"] = list(self.engram_orders)
        d["engram_layers"] = list(self.engram_layers)
        return d

    @classmethod
    def from_dict(cls, d):
        valid = {f.name for f in dataclasses.fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in valid})

    def to_json(self):
        return json.dumps(self.to_dict(), indent=2)


PRESETS = {
    # The released Needle 2 geometry: ~45M parameters.
    "needle2": dict(),
    # ~5M-parameter debug model with the same structure.
    "debug5m": dict(d_model=256, num_heads=4, num_kv_heads=2, num_layers=6,
                    engram_layers=(1, 4), engram_slots=2048),
    # Tiny model for CPU unit tests / local end-to-end runs.
    "tiny": dict(d_model=128, num_heads=2, num_kv_heads=1, num_layers=4,
                 engram_layers=(1, 2), engram_slots=512, max_seq_len=512),
}


def preset(name: str, **overrides) -> ModelConfig:
    d = dict(PRESETS[name])
    d.update(overrides)
    return ModelConfig(**d)
