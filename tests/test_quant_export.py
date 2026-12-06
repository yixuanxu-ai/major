import os
import subprocess

import numpy as np
import torch

from major import cq
from major.cact import CactFile, write_cact
from major.config import preset
from major.model import Major
from major.tokenizer import Tokenizer


def test_codebook_matches_release(needle2):
    assert np.array_equal(CactFile(needle2).codebook, cq.full_codebook())


def test_pack_unpack_roundtrip():
    rng = np.random.RandomState(0)
    for bits in (2, 3, 4):
        idx = rng.randint(0, 1 << bits, (7, 256)).astype(np.uint8)
        assert (cq.unpack_lsb(cq.pack_lsb(idx, bits), bits, 256) == idx).all()


def test_torch_cq_equals_numpy_export():
    w = np.random.RandomState(1).randn(40, 300).astype(np.float32)
    for bits in (2, 4):
        p, n = cq.cq_pack(w, bits)
        ref = cq.cq_unpack(p, n, 40, 300, bits)
        got = cq.cq_quantize_torch(torch.tensor(w), bits).numpy()
        assert np.array_equal(got, ref)


def test_tokenizer_blob_matches_release(needle2):
    assert Tokenizer().cact_blob() == CactFile(needle2).tokenizer_blob()


def _export_tiny(tmp_path, seed=0):
    torch.manual_seed(seed)
    m = Major(preset("tiny")).eval()
    # Perturb the zero/one-initialised tensors so parity exercises them.
    with torch.no_grad():
        for name, p in m.named_parameters():
            if p.dim() == 1 or "mhc_b" in name or "mhc_a" in name or "taps" in name:
                p.add_(torch.randn_like(p) * 0.1)
    path = tmp_path / "tiny.cact"
    write_cact(path, m.cfg, m.export_tensors(), Tokenizer().cact_blob())
    return m, path


def test_cact_roundtrip_dequant_equals_qat(tmp_path):
    m, path = _export_tiny(tmp_path)
    cf = CactFile(str(path))
    assert cf.config().to_dict() == {**m.cfg.to_dict(), "engram_heads": cf.config().engram_heads}
    t = cf.named_tensors()
    ref = m.export_tensors()
    q = cq.cq_quantize_torch(torch.tensor(ref["layers.0.q_proj"]), 2).numpy()
    assert np.abs(t["layers.0.q_proj"] - q).max() < 1e-5 * np.abs(q).max()
    q = cq.cq_quantize_torch(torch.tensor(ref["embedding"]), 4).numpy()
    assert np.abs(t["embedding"] - q).max() < 1e-5 * np.abs(q).max()


def test_tiny_model_engine_parity(tmp_path, engine):
    """Our own architecture, exported: PyTorch QAT forward (quant=1) must equal
    the C engine running the .cact."""
    m, path = _export_tiny(tmp_path)
    toks = [2, 4, 1209, 30, 5, 47, 900, 12, 8000, 3, 77, 77, 77, 1500, 6, 7, 31, 2047, 99, 5]
    with torch.no_grad():
        pt = m(torch.tensor([toks]), quant=1.0).numpy()[0]
    r = subprocess.run([engine, str(path), "logits", *map(str, toks)],
                       capture_output=True, text=True, check=True)
    eng = np.array(r.stdout.split(), np.float32).reshape(len(toks), -1)
    rel = np.abs(pt - eng).max() / np.abs(eng).max()
    assert rel < 2e-3, rel
    assert (pt.argmax(-1) == eng.argmax(-1)).all()


def test_tokenizer_matches_engine(needle2, engine):
    tok = Tokenizer()
    for s in ["Hi, how are you today?", "user\nWhat's 2+2? Résumé café ünïcode 😀",
              "<|im_start|>user\nhello<|im_end|>\n<|im_start|>assistant\n"]:
        r = subprocess.run([engine, needle2, "tok", s], capture_output=True, text=True, check=True)
        assert [int(x) for x in r.stdout.split()] == tok.encode(s), s
