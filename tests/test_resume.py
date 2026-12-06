import json
import os

import numpy as np
import torch

from major.data import ShardWriter, MixtureLoader
from major import train


def _fake_data(root):
    rng = np.random.RandomState(0)
    for src in ("tinystories", "simplewiki"):
        for split, n_docs in (("train", 400), ("val", 20)):
            w = ShardWriter(os.path.join(root, src, split, "000"), with_mask=False)
            for _ in range(n_docs):
                w.write(list(rng.randint(14, 8000, rng.randint(20, 120))) + [1])
            w.close()


def _losses(run):
    out = {}
    with open(os.path.join(run, "metrics.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            if "loss" in r:
                out[r["step"]] = r["loss"]
    return out


def _args(data, run, extra=()):
    return ["--stage", "pretrain", "--preset", "tiny", "--data", str(data), "--run", str(run),
            "--mixture", json.dumps({"tinystories": 0.6, "simplewiki": 0.4}),
            "--total-tokens", str(30 * 4 * 64), "--batch", "4", "--seq-len", "64",
            "--warmup-tokens", "512", "--lr", "3e-3", "--log-steps", "1",
            "--eval-tokens", "1e9", "--epoch-tokens", str(10 * 4 * 64),
            "--qat-start-tokens", "1024", "--qat-ramp-tokens", "2048", "--dtype", "fp32",
            "--qat-kv8", "--decay-mixture", json.dumps({"tinystories": 0.1, "simplewiki": 0.9}),
            *extra]


def test_kill_and_resume_continues_exactly(tmp_path):
    # Single-threaded CPU maths is bit-deterministic, so the resumed curve
    # must match the uninterrupted one exactly.
    torch.set_num_threads(1)
    data = tmp_path / "data"
    _fake_data(data)
    # Reference: uninterrupted 30 steps.
    ref = train.main(_args(data, tmp_path / "ref"))
    assert ref["step"] == 30
    # Interrupted: save every step, "crash" after 17 steps with no final save.
    r1 = train.main(_args(data, tmp_path / "cut", ["--save-minutes", "0"
                                                   , "--stop-after-steps", "17"]))
    assert r1["stopped"] and r1["step"] == 17
    ck = torch.load(tmp_path / "cut" / "latest.pt", weights_only=False)
    assert ck["step"] == 17 and ck["tokens_seen"] == 17 * 4 * 64
    assert set(ck) >= {"model", "optimizer", "scheduler", "scaler", "rng", "loader",
                       "config", "qat_mix", "args"}
    # Epoch checkpoint (every 10 steps) exists and is resumable by number.
    assert os.path.exists(tmp_path / "cut" / "epoch_001.pt")
    r2 = train.main(_args(data, tmp_path / "cut", ["--resume", "latest"]))
    assert r2["step"] == 30
    a, b = _losses(tmp_path / "ref"), _losses(tmp_path / "cut")
    diffs = [abs(a[s] - b[s]) for s in range(1, 31)]
    print("max loss diff over 30 steps:", max(diffs), ["%d:%.1e" % (i + 1, d) for i, d in enumerate(diffs)])
    assert max(diffs) == 0.0, diffs
    # Data position continues: both runs end at the same loader cursors.
    ca = torch.load(tmp_path / "ref" / "latest.pt", weights_only=False)["loader"]
    cb = torch.load(tmp_path / "cut" / "latest.pt", weights_only=False)["loader"]
    assert ca == cb
    assert ca["phase"] == "decay" and abs(ca["weights"]["simplewiki"] - 0.9) < 1e-9
    # --resume epoch=1 restarts from step 10.
    ck1 = torch.load(train.resolve_resume(str(tmp_path / "cut"), "epoch=1"), weights_only=False)
    assert ck1["step"] == 10


def test_mixture_schedule_is_pure_function_of_step(tmp_path):
    data = tmp_path / "data"
    _fake_data(data)
    w = {"tinystories": 0.7, "simplewiki": 0.3}
    l1 = MixtureLoader(str(data), w, 10, 32)
    for _ in range(5):
        l1.next()
    st = l1.state_dict()
    nxt = l1.next()
    l2 = MixtureLoader(str(data), w, 10, 32)
    l2.load_state_dict(st)
    nxt2 = l2.next()
    assert all((nxt[k] == nxt2[k]).all() for k in nxt)
    for _ in range(94):
        l1.next()
    c = l1.state_dict()["counts"]
    assert sum(c.values()) == 1000 and c["tinystories"] == 700
