import math

import numpy as np
import torch

from major import cq
from major.config import preset
from major.model import (Major, build_mask, engram_indices, offset_ok, rope_tables,
                         apply_rope, sinkhorn, hadamard_matrix)


def test_hadamard_orthonormal():
    H = hadamard_matrix(512)
    assert torch.allclose(H @ H.T, torch.eye(512), atol=1e-5)
    assert torch.allclose(H, H.T)


def test_sinkhorn_matches_reference():
    # 20 iterations (the Needle 2 value) leave rows ~1e-2 off at mHC-init
    # logit scales; the spec is "what the reference computes", not exactness.
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
    from ref_forward import sinkhorn as ref_sinkhorn
    torch.manual_seed(0)
    a = 4 * torch.eye(4) + torch.randn(5, 4, 4)
    P = sinkhorn(a, iters=20)
    assert np.allclose(P.numpy(), ref_sinkhorn(a.numpy()), atol=1e-6)
    assert torch.allclose(P.sum(-2), torch.ones(5, 4), atol=1e-5)


def test_engram_hash_matches_numpy_reference():
    # tools/ref_forward.py Ref.engram_kv hashing, re-done in numpy here.
    toks = np.array([5, 900, 17, 8191, 3, 3, 3, 1200], np.uint32)
    got = engram_indices(torch.tensor(toks[None].astype(np.int64)), (2, 3), 2, 8192)[0].numpy()
    T = len(toks)
    col = 0
    for oi, order in enumerate((2, 3)):
        for h in range(2):
            acc = np.full(T, np.uint32((0x9E3779B9 * (oi * 2 + h + 1)) & 0xFFFFFFFF), np.uint32)
            for j in range(order):
                sh = np.zeros(T, np.uint32)
                sh[j:] = toks[:T - j]
                acc = (acc ^ sh) * np.uint32(0x01000193)
            acc = acc ^ (acc >> np.uint32(15))
            assert (got[:, col] == acc % 8192).all()
            col += 1


def test_mask_and_offsets():
    seg = torch.tensor([[1, 1, 1, 2, 2, 0]])
    m = build_mask(seg, window=2)[0, 0]
    assert m[2, 1] and not m[2, 0]          # window 2
    assert not m[3, 2] and m[4, 3]          # segment boundary
    assert m[5, 5] and m[5].sum() == 1      # padding sees only itself
    ok = offset_ok(seg, 1)[0].tolist()
    assert ok == [0, 1, 1, 0, 1, 0]


def test_rope_is_relative():
    torch.manual_seed(0)
    q, k = torch.randn(64), torch.randn(64)
    c, s = rope_tables(64, 40, 1e5, "cpu")
    d1 = apply_rope(q, c[10], s[10]) @ apply_rope(k, c[3], s[3])
    d2 = apply_rope(q, c[37], s[37]) @ apply_rope(k, c[30], s[30])
    assert abs(d1 - d2) < 1e-4


def test_causality_and_packing():
    torch.manual_seed(0)
    m = Major(preset("tiny")).eval()
    toks = torch.randint(14, 8192, (1, 24))
    with torch.no_grad():
        full = m(toks)
        pre = m(toks[:, :12])
    assert torch.allclose(full[:, :12], pre, atol=1e-4)
    # Two documents packed in one row behave like two separate rows.
    seg = torch.tensor([[1] * 10 + [2] * 14])
    with torch.no_grad():
        packed = m(toks, seg)
        second = m(toks[:, 10:])
    assert torch.allclose(packed[:, 10:], second, atol=1e-4)


def test_param_count_needle2():
    m = Major(preset("needle2"))
    n = m.num_params()
    # Released total is 44.9M including the two probe heads (~1.5M), not used here.
    assert 43.0e6 < n < 43.7e6, n


def test_qat_mix_endpoints_and_ste():
    torch.manual_seed(0)
    w = torch.randn(16, 256, requires_grad=True)
    assert cq.cq_fake_quant(w, 2, 0.0) is w
    q = cq.cq_fake_quant(w, 2, 1.0)
    assert torch.allclose(q, cq.cq_quantize_torch(w.detach(), 2), atol=1e-6)
    q.sum().backward()
    assert torch.allclose(w.grad, torch.ones_like(w))     # straight-through
