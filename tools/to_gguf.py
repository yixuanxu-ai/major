#!/usr/bin/env python3
"""A .cact weight file as GGUF (architecture "needle2", FP16 tensors, tokenizer included).
  python tools/to_gguf.py models/major-1.cact out/major-1.gguf --name "Major 1" [--check]
The 2-bit CQ weights have no GGUF type, so they are stored dequantised as FP16: about 87 MB instead of 13 MB, same numbers to FP16 precision.
No released llama.cpp or Ollama implements this architecture, so they reject the file (unknown model architecture). --check loads the GGUF back into
the PyTorch model and compares logits with the .cact."""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gguf  # noqa: E402
import numpy as np  # noqa: E402
import sentencepiece as spm  # noqa: E402
from major.cact import CactFile  # noqa: E402
from major.config import ENGRAM_CONV_TAPS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCH = "needle2"
TEMPLATE = ("{% for m in messages %}<|im_start|>{{ m['role'] }}\n{{ m['content'] }}<|im_end|>\n{% endfor %}"
            "{% if add_generation_prompt %}<|im_start|>assistant\n{% endif %}")


def convert(src, dst, name):
    c = CactFile(src)
    cfg = c.config()
    w = gguf.GGUFWriter(dst, ARCH)
    w.add_name(name)
    w.add_context_length(cfg.kv_window)
    w.add_embedding_length(cfg.d_model)
    w.add_block_count(cfg.num_layers)
    w.add_feed_forward_length(cfg.d_model)
    w.add_head_count(cfg.num_heads)
    w.add_head_count_kv(cfg.num_kv_heads)
    w.add_key_length(cfg.head_dim)
    w.add_value_length(cfg.head_dim)
    w.add_rope_freq_base(cfg.rope_theta)
    w.add_sliding_window(cfg.kv_window)
    w.add_layer_norm_rms_eps(1e-6)
    w.add_file_type(gguf.LlamaFileType.MOSTLY_F16)
    orders, heads, sub = cfg.engram_geometry
    for k, v in {"mhc.lanes": cfg.mhc_lanes, "mhc.sinkhorn_iterations": cfg.sinkhorn_iters, "engram.slots": cfg.engram_slots, "engram.heads": heads,
                 "engram.sub_length": sub, "engram.conv_taps": ENGRAM_CONV_TAPS, "kv_bits": cfg.kv_bits}.items():
        w.add_uint32(f"{ARCH}.{k}", v)
    w.add_array(f"{ARCH}.engram.orders", list(orders))
    w.add_array(f"{ARCH}.engram.layers", list(cfg.engram_layers))
    sp = spm.SentencePieceProcessor(model_file=os.path.join(ROOT, "assets/needle2/tokenizer/tokenizer.model"))
    kind = lambda i: (gguf.TokenType.UNKNOWN if sp.is_unknown(i) else gguf.TokenType.CONTROL if sp.is_control(i) else gguf.TokenType.BYTE if sp.is_byte(i)
                      else gguf.TokenType.UNUSED if sp.is_unused(i) else gguf.TokenType.CONTROL if sp.id_to_piece(i).startswith("<|") else gguf.TokenType.NORMAL)
    w.add_tokenizer_model("llama")
    n = sp.get_piece_size()
    w.add_token_list([sp.id_to_piece(i).encode() for i in range(n)])
    w.add_token_scores([sp.get_score(i) for i in range(n)])
    w.add_token_types([int(kind(i)) for i in range(n)])
    w.add_bos_token_id(sp.bos_id()); w.add_eos_token_id(sp.piece_to_id("<|im_end|>")); w.add_pad_token_id(sp.pad_id()); w.add_unk_token_id(sp.unk_id())
    w.add_add_bos_token(False)
    w.add_chat_template(TEMPLATE)
    for k, a in c.named_tensors().items():
        w.add_tensor(k, np.ascontiguousarray(a, dtype=np.float16))
    w.write_header_to_file(); w.write_kv_data_to_file(); w.write_tensors_to_file(); w.close()
    return cfg


def check(src, dst):
    import torch
    from major.model import Major
    from major.tokenizer import Tokenizer
    c = CactFile(src)
    ref, got = c.named_tensors(), {t.name: np.array(t.data, np.float32).reshape([int(x) for x in reversed(t.shape)]) for t in gguf.GGUFReader(dst).tensors}
    assert ref.keys() == got.keys()
    tok, out = Tokenizer(), []
    ids = torch.tensor([tok.encode("The capital of France is Paris. My name is Major and I like to chat about")])
    for t in (ref, got):
        m = Major(c.config()).eval(); m.load_tensors(t)
        with torch.no_grad():
            out.append(m(ids)[0])
    err = ((out[0] - out[1]).abs().max() / out[0].abs().max()).item()
    same = bool((out[0].argmax(-1) == out[1].argmax(-1)).all())
    print(f"check: {len(got)} tensors, largest logit difference {err:.1e} relative, same top token at every position: {same}")
    assert same and err < 5e-3


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--name", default="Major 1"); ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.dst)), exist_ok=True)
    convert(a.src, a.dst, a.name)
    print(a.dst, f"{os.path.getsize(a.dst) / 1e6:.1f} MB")
    if a.check:
        check(a.src, a.dst)
