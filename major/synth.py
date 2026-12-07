"""Teacher-generated small talk and simple Q&A (Needle-style data synthesis).

A larger open model (default Qwen/Qwen2.5-7B-Instruct, Apache-2.0) writes
short, friendly English conversations from seed topics x personas x opener
styles. Replies are kept short (1-3 sentences) and simple, matching what a
45M model on a microcontroller can learn and what fits in 256 tokens.

Decontamination: a conversation is dropped if its first user turn shares an
exact normalised match or >= 60% of its word 4-grams with any of the 100
fixed evaluation prompts (evals/prompts_100.txt).
"""
from __future__ import annotations

import json
import random
import re

TOPICS = """weekend plans; a favourite food; cooking dinner; baking bread; the weather; a walk in the park;
gardening; a pet dog; a pet cat; birds outside the window; a trip to the beach; hiking in the mountains;
a new book; a favourite movie; music from childhood; learning a new language; starting a new job;
a busy day at work; a school project; studying for a test; a birthday party; a wedding; holidays with family;
moving to a new town; meeting neighbours; a rainy afternoon; a snowy day; spring flowers; autumn leaves;
summer heat; staying healthy; going for a run; yoga; sleeping better; drinking more water; a cold;
saving money; shopping for clothes; a farmers market; coffee; tea; breakfast ideas; a picnic; camping;
riding a bike; taking the train; a road trip; visiting a museum; a zoo trip; the ocean; the moon and stars;
planets; dinosaurs; volcanoes; rainforests; deserts; rivers; how plants grow; how bees make honey;
why the sky is blue; how rain forms; famous landmarks; capital cities; simple history facts;
inventions like the telephone; sports; football; swimming; board games; painting; drawing; knitting;
photography; playing the piano; learning the guitar; writing a letter; making friends; feeling lonely;
feeling nervous; feeling happy; being tired; staying motivated; tidying the house; a messy room;
a funny joke; a riddle; a short poem; a bedtime story; kindness; helping others; volunteering;
recycling; saving energy; caring for houseplants; a favourite colour; favourite seasons; animals of the farm;
wild animals; ocean animals; insects; healthy snacks; fruit and vegetables; a restaurant visit;
celebrating a success; apologising to a friend; saying thank you; good manners; planning a party""".split(";")

PERSONAS = ["a curious child", "a busy parent", "a university student", "a retired teacher",
            "a nurse after a long shift", "someone new to the city", "a teenager", "an office worker",
            "a farmer", "a traveller", "someone learning English", "a grandparent", "a shy person",
            "a cheerful person", "someone having a bad day"]

STYLES = ["starts with a greeting", "asks a simple question", "shares some news",
          "asks for advice", "asks for a short explanation", "asks for a fun fact",
          "asks for a short poem or story", "makes small talk", "says how they feel",
          "asks the assistant's opinion"]

SYSTEM = ("You write training conversations for a very small, friendly English chat assistant. "
          "Rules: plain simple English; the assistant answers in 1 to 3 short sentences, warm and "
          "on-topic, and asks a short follow-up question sometimes; facts must be correct and "
          "simple; no lists, no markdown, no code, no maths beyond simple numbers, no emojis; the "
          "assistant never claims to be human and never mentions being an AI unless asked. "
          "Output ONLY JSON: {\"turns\": [{\"role\": \"user\", \"text\": ...}, "
          "{\"role\": \"assistant\", \"text\": ...}, ...]} with 2, 4 or 6 turns.")


FOLLOW_KINDS = [
    "asks for a short story, poem or tip about a specific person or thing, then points out that the reply missed or got "
    "something wrong (for example 'wait, where is the girl?'); the assistant briefly apologises and fixes it using the user's details",
    "asks for something short, then asks to make it shorter, simpler, funnier or different; the assistant does it",
    "asks a question, then asks 'why?', 'what do you mean?' or 'can you give an example?'; the assistant explains using its earlier answer",
    "shares one fact about themselves, the assistant replies, then the user adds a second related detail; the assistant uses BOTH details",
    "asks for a short story, then asks 'what happened next?'; the assistant continues the same story with the same characters",
    "reacts casually to the previous reply (for example 'lol nice', 'thats cool', 'hmm ok'); the assistant answers naturally and keeps the topic",
    "types casually with slang and typos throughout (lowercase, 'u', 'whats', 'da', missing apostrophes); the assistant understands and answers cleanly",
    "talks about one topic, then abruptly asks a short unrelated question; the assistant answers ONLY the new question",
    "gives a very short message like 'yo' or 'sup' and the assistant greets back naturally, then the user says what they want",
]
FOLLOW_SYSTEM = SYSTEM.replace("with 2, 4 or 6 turns", "with 4 or 6 turns")


def build_followup_prompts(n: int, seed: int = 0):
    """Multi-turn prompts about CONTEXT: corrections, refinements, continuations,
    reactions, noisy typing and topic switches."""
    rng = random.Random(seed + 7919)
    out = []
    for i in range(n):
        topic = rng.choice(TOPICS).strip()
        persona = rng.choice(PERSONAS)
        kind = rng.choice(FOLLOW_KINDS)
        turns = rng.choice([4, 4, 6])
        out.append({"id": i, "messages": [
            {"role": "system", "content": FOLLOW_SYSTEM},
            {"role": "user", "content": f"Write a {turns}-turn conversation. The user is {persona}. The user {kind}. "
                                        f"Topic: {topic}. Keep every later turn consistent with what was said earlier."}]})
    return out


KNOW_DOMAINS = {
    "animals": "giraffes; zebras; dolphins; whales; eagles; wolves; bears; turtles; snakes; crocodiles; camels; koalas; bats; ants; sharks; seahorses; flamingos; parrots; hedgehogs; squirrels; rabbits; horses; sheep; pigs; goats; hens; ducks; elephants; monkeys; tigers; hippos; ostriches; jellyfish; crabs; lobsters; moths; ladybugs",
    "the human body": "the heart; the lungs; bones; muscles; teeth; skin; the brain; eyes; ears; the stomach; hair; nails; the tongue; the nose; the skeleton; vitamins; germs and washing hands; why we blink; why we yawn",
    "earth and space": "Saturn; Venus; Mars; stars; comets; eclipses; tides; earthquakes; rivers; deserts; islands; glaciers; caves; lakes; forests; thunder; lightning; fog; hail; wind; tornadoes; day and night; the equator; the north pole; coral reefs",
    "countries and places": "Japan; Egypt; Canada; Australia; Kenya; India; China; Mexico; Italy; Greece; Norway; Germany; Peru; Turkey; Thailand; Ireland; New York; the Amazon river; the Sahara; the Alps; the Great Wall of China; the pyramids; Antarctica",
    "food": "bread; cheese; rice; chocolate; apples; potatoes; milk; soup; pizza; bananas; carrots; oranges; noodles; cereal; butter; sugar; salt and pepper; vegetables; popcorn; yogurt; spices",
    "everyday things": "clocks; keys; scissors; umbrellas; bicycles; ships; phones; batteries; light bulbs; mirrors; glasses; wheels; tunnels; elevators; ladders; zippers; pencils; erasers; backpacks; blankets; candles; kettles; stairs",
    "history and culture": "castles; knights; pirates; Vikings; dinosaurs; the printing press; the wheel; the Olympics; festivals; museums; pianos; drums; flutes; mixing colours; shapes; ancient Rome; ancient Egypt; kings and queens; cowboys",
    "simple science": "static electricity; melting; evaporation; rust; shadows; echoes; sound; light; heat; friction; levers; roots and seeds; life cycles; soil; ice; steam; why ice floats; why things fall; why metal feels cold",
    "jobs": "firefighters; chefs; nurses; mail carriers; builders; artists; dentists; bakers; plumbers; police officers; librarians; scientists; vets; mechanics; astronauts; pilots; actors; singers",
    "sports and games": "basketball; tennis; cycling; chess; baseball; golf; rugby; hide and seek; board games; jigsaw puzzles; the Olympics; marathons; gymnastics",
    "time and calendar": "months; leap years; clocks; calendars; weekends; birthdays; time zones; sunrise; the four seasons",
}
KNOW_STYLES = ["asks a direct factual question", "asks 'why' or 'how'", "asks like a curious child",
               "types casually in lowercase with a couple of typos, and the assistant answers cleanly",
               "asks a follow-up that depends on the first answer (using words like 'it', 'they' or 'that')"]
KNOW_SYSTEM = ("You write training conversations for a very small English chat assistant that must give CORRECT, "
               "simple facts. Rules: plain English; every assistant answer is 1 to 3 short sentences and "
               "factually correct; if the assistant is not sure it says so briefly instead of guessing; no lists, "
               "no markdown, no code, no maths beyond counting; the assistant never claims to be human, never "
               "claims personal experiences, family or favourites. Output ONLY JSON: {\"turns\": [{\"role\": "
               "\"user\", \"text\": ...}, {\"role\": \"assistant\", \"text\": ...}, ...]} with 2 or 4 turns.")

# Subjects of the two eval sets (evals/prompts_100.txt, evals/prompts_v3.txt): teacher conversations whose
# USER turns mention any of these are dropped, so new training data stays topic-disjoint from the evals.
EVAL_KEYWORDS = set("""france paris sky blue bee honey penguin sun rainbow spider ocean tomato moon romeo juliet shakespeare
spanish spain mountain everest snow leaf leaves autumn volcano cow continent opposite library boil boiling cloud sleep
gravity bird internet exercise doctor refrigerator friendship recycling fish dream salty salt music tea breakfast
houseplant beach picnic cat dog london poem story mouse joke jokes guitar thank finger hand lion jungle caterpillar
butterfly panda ring hungary budapest hexagon currency dollar breathe frog tadpole soccer hammer nail heart blood pilot
stop sign violin brazil kangaroo alphabet mercury tricycle hiccup magnet purr bridge airplane plane rainforest onion soap
farmer train coat electricity egg swim swimming paper window car wash goldfish procrastinate chess pancake lost
lighthouse dragon market turtle riddle owl octopus fox puppy pasta sandwich sandwhich tavi sleepover haiku coffee
kite fox dinosaur""".split())


def mentions_eval_topic(text: str) -> bool:
    for w in re.findall(r"[a-z]+", text.lower()):
        for v in (w, w[:-1] if w.endswith("s") else w, w[:-2] if w.endswith("es") else w):
            if v in EVAL_KEYWORDS:
                return True
    return False


def build_knowledge_prompts(n: int, seed: int = 0):
    """Short factual Q&A over broad subjects, topic-disjoint from both eval sets."""
    rng = random.Random(seed + 104729)
    out = []
    while len(out) < n:
        domain = rng.choice(list(KNOW_DOMAINS))
        items = [x.strip() for x in KNOW_DOMAINS[domain].split(";")]
        subj = rng.choice(items)
        if mentions_eval_topic(subj):
            continue
        turns = rng.choice([2, 2, 2, 4])
        style = rng.choice(KNOW_STYLES)
        out.append({"id": len(out), "messages": [
            {"role": "system", "content": KNOW_SYSTEM},
            {"role": "user", "content": f"Write a {turns}-turn conversation about {subj} ({domain}). The user "
                                        f"{style}. Keep the facts simple and correct. Vary the wording."}]})
    return out


def build_prompts(n: int, seed: int = 0):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        topic = rng.choice(TOPICS).strip()
        persona = rng.choice(PERSONAS)
        style = rng.choice(STYLES)
        turns = rng.choice([2, 2, 4, 4, 6])
        out.append({"id": i, "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Write a {turns}-turn conversation. The user is {persona} "
                                        f"who {style}, about: {topic}. Vary the wording; do not "
                                        f"start with 'Hi' every time."}]})
    return out


def parse(text: str):
    """Accept the requested {"turns": [{"role", "text"}]} plus common variants
    the teacher produces: "content"/"message" keys, capitalised roles,
    [{"user": ...}, {"assistant": ...}] items, or a bare list."""
    m = re.search(r"[\[{].*[\]}]", text, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return _parse_loose(text)
    turns = obj.get("turns", obj.get("conversation", obj.get("messages"))) \
        if isinstance(obj, dict) else obj
    if not isinstance(turns, list) or len(turns) < 2:
        return None
    out = []
    for i, t in enumerate(turns):
        role = "user" if i % 2 == 0 else "assistant"
        if not isinstance(t, dict):
            return None
        if "role" in t:
            r = str(t["role"]).lower()
            txt = t.get("text", t.get("content", t.get("message", "")))
        elif len(t) == 1:
            r, txt = next(iter(t.items()))
            r = str(r).lower()
        else:
            return None
        if r not in (role, "human" if role == "user" else "ai") or not str(txt).strip():
            return None
        out.append((role, str(txt).strip()))
    if len(out) % 2:
        out = out[:-1]
    return out or None


_LOOSE = re.compile(r'"(?:role"\s*:\s*")?(user|assistant)"\s*[,:]\s*(?:"(?:text|content|message)"\s*:\s*)?"((?:[^"\\]|\\.)*)"')


def _parse_loose(text: str):
    """Recover turns from near-JSON such as {"role": "assistant": "..."} (a key
    dropped by the teacher). Requires strict user/assistant alternation."""
    out = []
    for role, body in _LOOSE.findall(text):
        try:
            body = json.loads('"' + body + '"')
        except json.JSONDecodeError:
            body = body.replace('\\"', '"')
        out.append((role, body.strip()))
    if len(out) % 2:
        out = out[:-1]
    if len(out) < 2 or any(r != ("user" if i % 2 == 0 else "assistant") for i, (r, _) in enumerate(out)):
        return None
    if any(not t for _, t in out):
        return None
    return out


def _grams(s, n=4):
    w = re.sub(r"[^a-z0-9 ]", " ", s.lower()).split()
    return {tuple(w[i:i + n]) for i in range(max(0, len(w) - n + 1))} or {tuple(w)}


def contaminated(first_user: str, eval_prompts: list[str]) -> bool:
    norm = " ".join(re.sub(r"[^a-z0-9 ]", " ", first_user.lower()).split())
    # an eval turn appearing whole inside a longer user turn ("Hello! What is the moon?")
    padded = f" {norm} "
    for p in eval_prompts:
        for turn in p.split("||"):
            pn = " ".join(re.sub(r"[^a-z0-9 ]", " ", turn.lower()).split())
            k = len(pn.split())
            if k >= 2 and f" {pn} " in padded and len(norm.split()) <= 2 * k + 3:
                return True
    g = _grams(first_user)
    for p in eval_prompts:
        for turn in p.split("||"):
            pn = " ".join(re.sub(r"[^a-z0-9 ]", " ", turn.lower()).split())
            if norm == pn:
                return True
            pg = _grams(turn)
            if pg and len(g & pg) / len(pg) >= 0.6 and len(pg) >= 2:
                return True
    return False


# ---------------------------------------------------------------- E18: conversations that keep going, and facts inside conversations
CONT_SYSTEM = (
    "You write training conversations for a tiny, plain-spoken English chat assistant. The assistant is NOT a polished assistant. Its voice: "
    "1 or 2 short sentences, about 6 to 22 words in total, everyday words, contractions, at most one exclamation mark, at most one question. "
    "It always answers what the user JUST said, using the user's own words or details, and keeps the same thread going: one natural follow-up "
    "question about that thread, never a generic one. It never says 'Certainly', 'Great question', 'Absolutely', 'I'd be happy to', 'feel free', "
    "'let me know if', 'as an AI', or 'How can I assist'. No lists, no markdown, no emojis, no advice dumps, no long explanations. It is not human and "
    "never pretends to have a job, family or body. When the user says who they are (a name, a job), the assistant acknowledges THEM and never "
    "takes that role itself. Facts must be correct and simple. The user types like a real person: lowercase, short, sometimes just 'yeah' or 'idk'.\n"
    "Style examples (copy the voice, not the content):\n"
    "user: i've been learning the cello | assistant: Cello is a lovely sound. What made you pick it?\n"
    "user: my sister showed me | assistant: Nice, was it her instrument? Do you two play together?\n"
    "user: idk sometimes | assistant: That's okay. What do you like playing most when you do?\n"
    "user: uhm so you see... | assistant: Take your time. What were you going to say?\n"
    "Output ONLY JSON: {\"turns\": [{\"role\": \"user\", \"text\": ...}, {\"role\": \"assistant\", \"text\": ...}, ...]} with the requested number of turns, "
    "starting with the user and ending with the assistant.")

CONT_BEHAVIOURS = [
    "shares something they like or did, then answers each of the assistant's questions in a few words",
    "answers the assistant's questions with very short replies like 'yeah', 'idk', 'maybe' or 'kinda', so the assistant has to keep the chat alive from another angle",
    "starts a sentence and trails off ('uhm so you see...', 'well...'), and the assistant waits patiently, then the user finishes the thought",
    "introduces themselves with a name and a job or situation, then keeps chatting about it; the assistant acknowledges THEM and never claims the same job",
    "talks about one thing, adds a second related detail, then asks 'what about it?' or 'why is that?' using 'it' or 'that'; the assistant uses the right earlier detail",
    "changes the subject suddenly ('anyway...', 'ok new topic'); the assistant follows the new subject only",
    "tells the assistant it misunderstood ('no i meant...'), and the assistant corrects itself briefly and carries on",
    "is a bit sad, tired or excited about something small; the assistant reacts kindly in one short sentence and asks what happened",
    "asks the assistant a casual question about itself or its opinion, then follows up on the answer",
    "gives opinions about one topic; the assistant reacts to the specific opinion and asks about one detail of it",
]
CONT_TURNS = [4, 6, 6, 8, 8]


def build_continue_prompts(n: int, seed: int = 0):
    rng = random.Random(seed + 7001)
    from .convo import D
    from .think import TOPICS as TT
    topics = [t.strip() for t in TOPICS if t.strip()] + [e.replace("my ", "their ") for d in D.values() for e in d[0]] + TT
    out = []
    while len(out) < n:
        topic = rng.choice(topics)
        if mentions_eval_topic(topic):
            continue
        beh = rng.choice(CONT_BEHAVIOURS)
        k = rng.choice(CONT_TURNS)
        out.append({"id": len(out), "messages": [
            {"role": "system", "content": CONT_SYSTEM},
            {"role": "user", "content": f"Write a {k}-turn conversation about: {topic}. The user is {rng.choice(PERSONAS)} and {beh}. Use specific, concrete details (names, objects, places) that "
                                        f"are different every time; do not start with 'Hi'."}]})
    return out


FACTCHAT_STYLES = [
    "mentions the subject casually, then asks one simple factual question about it, then reacts and asks a second related question",
    "chats about their day, then wonders out loud about a fact related to the subject ('how many...', 'what is...')",
    "asks a fact question, gets a short answer, then says 'wait really?' or 'why?'; the assistant explains in one sentence using the same fact",
    "says something wrong about the subject by mistake; the assistant gently gives the right simple fact in one sentence",
]


def build_factchat_prompts(n: int, seed: int = 0):
    rng = random.Random(seed + 9109)
    out = []
    while len(out) < n:
        domain = rng.choice(list(KNOW_DOMAINS))
        subj = rng.choice([x.strip() for x in KNOW_DOMAINS[domain].split(";")])
        if mentions_eval_topic(subj):
            continue
        k = rng.choice([4, 4, 6])
        out.append({"id": len(out), "messages": [
            {"role": "system", "content": CONT_SYSTEM},
            {"role": "user", "content": f"Write a {k}-turn conversation about {subj} ({domain}). The user {rng.choice(FACTCHAT_STYLES)}. Every fact the assistant states "
                                        f"must be simple, well known and correct (if you are not sure, have the assistant say it is not sure instead). Keep the assistant's voice."}]})
    return out
