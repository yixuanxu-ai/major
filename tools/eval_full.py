#!/usr/bin/env python3
"""Does it get worse as the chat fills its memory? The same 14 checkable messages after clean small talk of growing length.  python tools/eval_full.py model.cact out.json [workers]   (NO_CALC=1 as in eval_planned.py)"""
import asyncio, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "web"))
import server  # noqa: E402
FILL = [("hey", "Hi! How's it going?"), ("pretty good, just got home", "Nice! What did you get up to today?"), ("i went to the park with a friend", "That sounds lovely. Was it busy there?"), ("not really, it was cold", "Cold days can be nice for a walk. Did you bring a warm coat?"),
        ("yeah and a scarf", "Smart! What did you do at the park?"), ("we fed the ducks", "Cute! Ducks are fun to watch. Did they come close?"), ("super close lol", "Ha, they must have been hungry. Did you take any photos?"), ("a few", "Nice. Which one is your favourite?"), ("one where a duck is looking right at me", "That sounds like a great photo. You could print it."),
        ("maybe i will", "It would look good on a wall. Do you like taking photos?"), ("sometimes, when i travel", "Travel photos are great for memories. Where did you go last?"), ("the beach, last summer", "Lovely! Did you swim or just relax?"), ("both", "The best kind of beach day. Was the water warm?"), ("kinda warm", "That's good enough for a swim. Did you find any shells?"),
        ("yes a big one", "Nice find! Do you still have it?"), ("its on my shelf", "A nice little reminder of summer. What else is on your shelf?"), ("some books and a plant", "Plants make a room feel calm. What kind is it?"), ("a cactus", "Great choice, they are easy to look after. Does it have a name?"), ("no lol", "Maybe it needs one! What would suit a cactus?"), ("spike", "Spike is perfect. How often do you water it?"),
        ("once a month", "That's about right for a cactus. You're taking good care of it."), ("thanks", "You're welcome! What are you doing this evening?"), ("watching a movie", "Fun! What kind of movies do you like?"), ("funny ones", "Good pick for a cosy evening. Do you have snacks ready?"), ("popcorn", "A classic! Sweet or salty?"), ("salty", "Good choice. I hope the movie is a good one.")]
ASK = [("what is 23 + 48", r"\b71\b"), ("whats 9 times 7", r"\b63\b"), ("what is 80 minus 35", r"\b45\b"), ("Nora had 12 pens and lost 4. How many are left?", r"\b8\b"), ("what is the capital of france?", "paris"), ("whats the capital of japan", "tokyo"), ("what is the capital of egypt?", "cairo"), ("who are you?", "major"), ("are you a robot?", "major|program|model|ai\\b|not (a )?(human|person)"),
       ("tell me a joke", r"\?|because"), ("who was albert einstein?", "physic|scien"), ("what is a volcano?", "lava|magma|mountain|erupt|rock"), ("my name is Ruben", "ruben"), ("thank you", "welcome|happy to|no problem|glad|any ?time")]


async def main(model, out, workers):
    server.MODELS["eval"] = model
    if not os.environ.get("NO_CALC"): server.CALC.add("eval")
    if "think" in model: server.PLANNED.add("eval")
    H = {0: 0}
    for want in (150, 300, 400, 470, 560): H[want] = next((k for k in range(1, len(FILL) + 1) if server.count_context("eval", FILL[:k]) >= want), len(FILL))
    sem, rows = asyncio.Semaphore(workers), []
    async def one(lv, k, q, rx):
        async with sem:
            e = server.Engine("eval", 0.3, 100); await e.start()
            for u, a in FILL[:k]: await e.feed(u, a)
            t = ""
            async for d, _ in e.ask(q): t += d or ""
            await e.stop(); a = (re.match(r"^\s*Thinking:.*?Answer:\s*(.*)$", t, re.S) or [None, t])[1]
            rows.append({"level": lv, "used": server.count_context("eval", FILL[:k]) if k else 0, "q": q, "reply": t.strip(), "ok": bool(re.search(rx, a, re.I))})
    await asyncio.gather(*(one(lv, k, q, rx) for lv, k in H.items() for q, rx in ASK))
    json.dump(rows, open(out, "w"), indent=0)
    for lv in H:
        R = [r for r in rows if r["level"] == lv]; print(f"  {R[0]['used']:4d} tokens ({round(100*R[0]['used']/512):3d}%): {sum(r['ok'] for r in R)}/{len(R)}", "   wrong:", [(r["q"][:22], r["reply"].replace("\n", " / ")[:60]) for r in R if not r["ok"]][:4])
asyncio.run(main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3))
