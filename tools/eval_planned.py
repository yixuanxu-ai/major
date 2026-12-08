#!/usr/bin/env python3
"""Replies from a planning model the way the server serves it: every earlier reply is stripped to its answer, and the context is rebuilt each turn.
  python tools/eval_planned.py model.cact prompts.txt out.jsonl [max_new]      (prompts: turns joined by ||, like nd_chat)"""
import asyncio, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "web"))
import server  # noqa: E402


async def main(model, prompts, out, max_new):
    server.MODELS["eval"] = model
    if not os.environ.get("RAW"):                              # RAW=1 for Major 1: the server leaves its working in the history
        server.PLANNED.add("eval")
    if not os.environ.get("NO_CALC"):                          # NO_CALC=1 for models trained before E23
        server.CALC.add("eval")
    rows = []
    for line in open(prompts):
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        users, hist, turns = line.split("||"), [], []
        for u in users:
            e = server.Engine("eval", 0.3, max_new)
            await e.start()
            for hu, ha in hist:
                await e.feed(hu, ha)
            text = ""
            async for delta, stats in e.ask(u):
                if delta:
                    text += delta
            await e.stop()
            turns.append({"user": u, "reply": text.strip()})
            hist.append((u, text.strip()))
        rows.append({"turns": turns})
    open(out, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    print("wrote", out, len(rows))


asyncio.run(main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 120))
