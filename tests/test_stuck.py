"""The server ends a reply that is stuck in a loop, and a planning model always ends with an answer."""
import asyncio, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web"))
import server


def test_loop_pattern():
    for t in ("ytkjf" + "h" * 14, "ab" * 13, "no no " * 13):
        assert server.LOOP.search(t)
    for t in ("Yoooooo! What's up?", "hahahahaha", "Hmmmmmm, let me think", "1000000", "Why did the bicycle fall over? It was two tired."):
        assert not server.LOOP.search(t)


def test_missing_answer():
    assert server.UNREADABLE in server.missing_answer("major-1-think", "Thinking:\n- asks: ytk")
    assert server.missing_answer("major-1-think", "Thinking:\n- key: Hi\nAnswer: Hi") == ""
    assert server.missing_answer("major-1", "Thinking: 2 + 2") == ""


def run(model, chunks, monkeypatch):
    class Fake:
        def __init__(self, *sig): self.sig, self.turns, self.proc, self.last_used = sig, 0, None, 0
        async def start(self): pass
        async def stop(self): pass
        async def feed(self, u, a): pass
        async def ask(self, text):
            for c in chunks: yield c, None
            yield "", (len(chunks), 5)
    monkeypatch.setattr(server, "Engine", Fake)
    async def go(): return [e async for e in server.generate("t", model, "x", [], 0.3, 64)]
    ev = asyncio.run(go())
    return "".join(e.get("t", "") for e in ev), ev


def test_stuck_plan_gets_an_answer(monkeypatch):
    text, ev = run("major-1-think", ["Thinking:\n- asks: ytkjf"] + ["hh"] * 100, monkeypatch)
    assert text.endswith("Answer: " + server.UNREADABLE) and len(text) < 120 and ev[-1]["done"]


def test_out_of_tokens_inside_the_plan(monkeypatch):
    text, ev = run("major-1-think", ["Thinking:\n", "- asks: something"], monkeypatch)
    assert text.endswith(server.UNREADABLE) and ev[-1]["done"]


def test_normal_replies_are_untouched(monkeypatch):
    parts = ["Thinking:\n- key: Hi!", "\nAnswer: ", "Hi! What's up?"]
    assert run("major-1-think", parts, monkeypatch)[0] == "".join(parts)
    assert run("major-1", ["Hello", " there"], monkeypatch)[0] == "Hello there"


def test_context_count_drops_old_plans():
    plan = "Thinking:\n- asks: hi\n- key: Hello there!\nAnswer: Hello there!"
    server.MODELS.setdefault("major-1-think", "x")
    assert server.count_context("major-1-think", [("hi", plan)]) == server.count_context("major-1-think", [("hi", "Hello there!")]) < server.count_context("major-1", [("hi", plan)])
    assert server.count_context("major-1", []) == 0
