"""nd_chat_feed restores context exactly: replaying (user, reply) pairs with /feed must give the
same next reply as having generated those turns live (greedy), and the serving build
(nd_serve --threads 2) must match the reference nd_chat byte for byte."""
import os
import re
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVE = os.path.join(ROOT, "build", "host", "nd_serve")
CHAT = os.path.join(ROOT, "build", "host", "nd_chat")
MODEL = next((os.path.join(ROOT, f) for f in ("major_v2.cact", "major.cact") if os.path.exists(os.path.join(ROOT, f))), None)
pytestmark = pytest.mark.skipif(not (MODEL and os.path.exists(SERVE) and os.path.exists(CHAT)),
                                reason="needs build/host/{nd_serve,nd_chat} and a model file")


def run(binary, lines, *extra):
    p = subprocess.run([binary, MODEL, "--temp", "0", "--max-new", "40", *extra],
                       input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=300)
    body = p.stdout.split("\n> ", 1)[1]
    segs = re.split(r"\n\[\d+ tokens, \d+ ms host\]\n> ", body)
    return [re.sub(r"^(> )+", "", s.strip()) for s in segs[:-1]]


def test_feed_restores_context_exactly():
    turns = ["hi", "what do u do?", "can u tell me a story about a fox?", "make it shorter pls"]
    live = run(SERVE, turns, "--threads", "2")
    fed = run(SERVE, [f"/feed {u}\t{a}" for u, a in zip(turns[:3], live[:3])] + [turns[3]], "--threads", "2")
    assert fed == [live[3]]


def test_threaded_serving_build_matches_reference():
    prompts = ["hey, who are you?", "tell me about trains", "my name is zorb, whats my name"]
    assert run(SERVE, prompts, "--threads", "2") == run(CHAT, prompts)
