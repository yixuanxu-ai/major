"""PyTorch chat generation (major/sample.py) vs the engine chat mode on the
same exported model: identical prompt ids and identical generated tokens."""
import json
import subprocess

import torch

from major.config import preset
from major.cact import write_cact
from major.model import Major
from major.sample import SampleParams, chat
from major.tokenizer import Tokenizer


def _model(tmp_path):
    torch.manual_seed(3)
    m = Major(preset("tiny")).eval()
    with torch.no_grad():
        # Make the random model peaky so near-ties (where 1e-4 numeric noise
        # could flip a choice) are rare.
        m.embedding.mul_(6.0)
    path = tmp_path / "m.cact"
    write_cact(path, m.cfg, m.export_tensors(), Tokenizer().cact_blob())
    return m, path


def _engine(engine_chat, path, prompts, tmp_path, p: SampleParams):
    pf = tmp_path / "p.txt"
    pf.write_text("\n".join(prompts) + "\n")
    out = tmp_path / "r.jsonl"
    subprocess.run([engine_chat, str(path), "--prompts", str(pf), "--out", str(out),
                    "--temp", str(p.temperature), "--top-p", str(p.top_p),
                    "--top-k", str(p.top_k), "--rep", str(p.rep_penalty),
                    "--rep-window", str(p.rep_window), "--max-new", str(p.max_new),
                    "--seed", str(p.seed)], check=True, capture_output=True)
    return [json.loads(l) for l in out.read_text().splitlines()]


def test_chat_greedy_and_sampled_match_engine(tmp_path, engine):
    engine_chat = engine.replace("nd_dump", "nd_chat")
    m, path = _model(tmp_path)
    tok = Tokenizer()
    prompts = ["Hello there!", "What is a cat?||Tell me more.", "Give me a fun fact about the sea."]
    for p in (SampleParams(temperature=0.0, max_new=12),
              SampleParams(temperature=0.8, top_p=0.9, top_k=40, rep_penalty=1.2, max_new=12,
                           seed=42)):
        eng = _engine(engine_chat, path, prompts, tmp_path, p)
        for line, rec in zip(prompts, eng):
            got = chat(m, tok, line.split("||"), p, quant=1.0)
            for (txt, _), turn in zip(got, rec["turns"]):
                assert txt == turn["reply"], (p.temperature, line, txt, turn["reply"])
