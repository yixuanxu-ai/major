"""Short written plans before a reply (E17c).

The model writes, before each answer:
    Thinking:
    - asks: what the user means, with their own key words (a pronoun like "it" is resolved)
    - about: what "it" / "that" refers to (only for follow-ups)
    - remember: an earlier thing the user said that this question points at
    - format: a rule from the question ("exactly one word")
    - key: the literal start of the answer
    Answer: <the answer, which begins with the key>

Only the reply being written gets a plan. Earlier replies stay as plain answers in the context (the server strips old plans), so a long
chat keeps its 512 tokens for the conversation, and training matches that: the loss is on the last reply only.
The key being copied into the answer ties the answer to the plan (copying is the one thing a small model does reliably).
Plans are written by rules from the user's message and the reply that was already there. They are routing and bookkeeping, not facts."""
from __future__ import annotations

import random
import re

W = lambda t: re.findall(r"[a-z0-9']+", t.lower())
STOP = set("a an the is are was were am be to of in on at for and or but my me i you your it this that what which who where when how do does did can could would should will tell about with from by as if so not no yes".split())

GREETWORD = r"(hi+|hel+o+|he+y+|yo+|sup|hola|howdy|hiya|ayo|oi|wassup|whats up|what'?s up|good (morning|afternoon|evening)|greetings)"
GREETONLY = re.compile(rf"^\s*{GREETWORD}\W*(there|everyone|major|man|bro|dude|buddy|friend)?\W*$", re.I)
OPENER = re.compile(rf"^(?:(?:uh+m*|um+|hmm+|oh|okay|ok|so|well|alright|like|and|but|{GREETWORD}|please|pls)\b[\s,.!]*)+", re.I)
THANKS = re.compile(r"\b(thanks|thank you|thx|ty|cheers|appreciate)\b", re.I)
BYE = re.compile(r"\b(bye|goodbye|see you|see ya|gtg|gotta go|good night|cya|talk later)\b", re.I)
HOWRU = re.compile(r"\bhow (are|r) (you|u)\b|\bhow'?s it going\b|\bhow have you been\b", re.I)
IDENT = re.compile(r"\b(who are you|what are you|your name|who made you|who built you|who created you|are you (an? )?(ai|bot|robot|human|real)|who is major|what is major)\b", re.I)
JOKE = re.compile(r"\b(joke|make me laugh|something funny|pun)\b", re.I)
STORY = re.compile(r"\b(story|tale|bedtime)\b", re.I)
POEM = re.compile(r"\b(poems?|poetry|poetic|haiku|limerick|sonnet|rhyme|song lyrics)\b", re.I)
CODE = re.compile(r"\b(code|coding|python|javascript|program|programming|script|function|html|css|java|c\+\+|debug|sql|bug)\b", re.I)
ABILITY = re.compile(r"^\s*(can|could|do|are|will) (you|u|ya)\b", re.I)
CONFUSED = re.compile(r"^\s*(wym|wdym|wut|wat|huh|\?+|what do (you|u) mean|idk what|that makes no sense|u lost me|wait what)", re.I)
ASSENT = re.compile(r"^\s*(yes|yeah|yea|yep|sure|ok|okay|alright|no|nope|nah|maybe|cool|nice|lol|haha|wow|great|fine)\b", re.I)
NO = re.compile(r"^\s*(no|nope|nah|not really)\b", re.I)
REACT = re.compile(r"^\s*(lol|omg|wow|haha|yay|bruh|nice|cool|wo+|aww|ooh|ha|hehe|oof|yes|yep|ayy)\W*$", re.I)
TELLABOUT = re.compile(r"^\s*(?:tell me (?:something )?about|what(?:'s| is| are| was) (?:an? |the )?|who (?:is|was|are) |where (?:is|are) |why (?:is|are|do|does) |how (?:do|does|can) |explain |describe |what about |give me (?:a |an )?)(.*)$", re.I)
ABOUT = re.compile(r"\b(?:know|learn|talk|hear|read|ask|chat|discuss|teach me|tell me|explain|curious)\w*(?: me)?(?: (?:a bit |a little )?more)? (?:about|on)\s+(.+)$|\b(?:about|regarding)\s+(.+)$", re.I)
ADVICE = re.compile(r"\b(what to do|what do i do|something to do|nothing to do|bored|should i|any (tips|ideas|advice)|suggest|recommend|ideas? for|what (can|should) i|help me (decide|choose|pick|plan))\b", re.I)
HELP = re.compile(r"\b(help me|help with|can you help|could you help|assist)\b", re.I)
REMEMBER_Q = re.compile(r"\b(my|remember|again|i told|i said|earlier)\b", re.I)
PRON = re.compile(r"\b(it|that|this|them|those|these|he|she|they|him|her|one|there)\b", re.I)
MORE = re.compile(r"\b(more|further|deeper|details?|elaborate|explain|teach|example|another)\b", re.I)
DECLINE = re.compile(r"^(i'?m (not good|too small|not able|not really)|i can'?t|i cannot|no, i can'?t|not really|sorry, i can'?t|i don'?t (do|know how))", re.I)
LEAD = re.compile(r"^(?:can|could|would|will) (?:you|u) (?:please |pls )?(?:help me (?:with |to )?|tell me |write me |write |give me |show me |make me |make |explain |do |suggest )?|^(?:i (?:want|need|would like) (?:you )?to |i want |i need |i'?d like )|^(?:tell me|show me|give me|write me|write|explain|describe) ", re.I)
PUZZLE = re.compile(r"step by step|\bpuzzle\b|\briddle\b|explain your reasoning|how can you (determine|figure|find)|\bbrain ?teaser\b", re.I)
POEMREQ = re.compile(r"\b(write|compose|make|create|give me|want|need)\b.*\b(poems?|haiku|limericks?|sonnets?|rhymes?)\b|\b(poems?|haiku|limericks?) (about|on|pls|please)\b", re.I)
POINTBACK = re.compile(r"^\s*((can|could|will|would) (you|u|ya)( (do|help( me)?( with)?) (it|that|this))?( (for me|pls|please))?|(is )?(that|this) (ok|okay|possible|alright)|can ya|you (can|able to) do (it|that))\W*$", re.I)
SMALL = re.compile(r"^(nice|ok|okay|sure|thanks|thank you|cool|great|wow|haha|lol|yes|no|yeah|yep|alright|fine|good|got it|i see)\W*$", re.I)
NUMW = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10}
FORMATS = [(re.compile(r"\b(exactly |just |only )?(one|a single|1)[- ]word\b|\bsingle word\b", re.I), "exactly one word"),
           (re.compile(r"\b(in |using )?(one|a single|1) (short )?sentence\b", re.I), "one short sentence"),
           (re.compile(r"\byes or no\b|\bonly yes\b", re.I), "yes or no"),
           (re.compile(r"\bin (\d+|two|three|four|five|ten) words\b", re.I), "a few words")]


def _collapse(t):
    return re.sub(r"(\w)\1{2,}", r"\1", t.strip())                       # yoooooo -> yo


def _sents(t):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", t.strip()) if x.strip()]


def _main(u):
    """The sentence of a user message that carries the request: skips reactions like 'nice.' and filler openers, prefers a question."""
    ss = [x for x in _sents(u) if not SMALL.match(x)] or _sents(u) or [u]
    qs = [x for x in ss if x.endswith("?")]
    m = (qs or ss)[-1] if qs else ss[-1]
    if len(ss) > 1 and m is ss[-1] and POINTBACK.match(OPENER.sub("", m)):          # "help me with code. can ya do it?" -> the request is the sentence before
        m = ss[-2]
    return OPENER.sub("", _collapse(m)).strip() or m


def _clip(text, n=8):
    ws = re.sub(r"[^\w\s'+\-*/=%.]", " ", text).split()
    return " ".join(ws[:n]).rstrip(".")


INTO = re.compile(r"\b(?:been into|got into|getting into|really into|into|really like|i like|i love|love|curious about|thinking about|obsessed with|interested in)\s+(.+)$", re.I)
TAIL = re.compile(r"\s+(lately|today|recently|a lot|these days|so much|right now|at the moment)$", re.I)


SUBJ = re.compile(r"^(?:i|i'm|im|i've|ive|we)\b[\s']*(?:(?:am|was|have|had|got|get|just|really|also|want to|wanna|went to|go to|going to|been|love|loved|like|liked|started|finished|made|spent the weekend on|spent|thinking about|working on|doing|stressed about|bored with|playing with|doing for|want to eat|want to get better at|want to go to|thinking about visiting|dream is to visit|just got back from|can't stop with|have been)\b\s*)*", re.I)
TAIL2 = re.compile(r"\s+(last (summer|year|week|night)|today|yesterday|tomorrow|lately|recently|this weekend|all weekend|for years|now|a lot)$", re.I)


def _topic(u):
    m = _main(u).rstrip("?!. ")
    i = INTO.search(m)
    if i and not m.endswith("?"):
        return _clip(TAIL.sub("", i.group(1))).lower()
    a = ABOUT.search(m)
    if a:
        return _clip(a.group(1) or a.group(2)).lower()
    t = TELLABOUT.match(m)
    base = t.group(1) if t and t.group(1).strip() else LEAD.sub("", m)
    if base == m:                                                          # "i went to spain last summer" -> "spain"
        base = TAIL2.sub("", SUBJ.sub("", m)).strip() or m
    return _clip(base).lower()


def _format(u):
    for rx, name in FORMATS:
        if rx.search(u):
            return name
    m = re.search(r"\b(list|name|give me) (\d+|two|three|four|five) ", u, re.I)
    return f"a list of {m.group(2)}" if m else None


def _key(reply, lo=6, hi=16):
    ss = _sents(reply) or [reply.strip()]
    first = ss[0]
    for nxt in ss[1:]:
        if len(first.split()) >= lo:
            break
        first += " " + nxt
    return " ".join(first.split()[:hi]).rstrip(",;:")


def is_mash(u):
    """A held-down key or random typing: 'aaaaaaaaaaaa', 'asdfghjkl', 'jjjjkkkk'. Stretched words ('yooooo', 'heyyyy', 'lolll') are NOT spam."""
    t = u.strip().lower()
    letters = re.sub(r"[^a-z]", "", t)
    if len(letters) < 6 or len(t.split()) > 2:
        return False
    c = _collapse(letters)
    if re.fullmatch(r"h*m+|br+|z+|sh+|p?f+|gr+|u+gh+|a+r+gh+|tsk+", letters):      # hmmmm, brrrr, zzzz, shhh, ughhh are things people say
        return False
    if GREETONLY.match(c) or REACT.match(c) or c in ("no", "yes", "woah", "wow", "nooo", "so", "yay", "oh", "ok", "um", "uh"):
        return False
    if re.search(r"(asdf|sdfg|dfgh|fghj|ghjk|hjkl|qwer|wert|zxcv|xcvb|lkjh|poiu)", letters):
        return True
    if len(c) <= 2 or len(set(letters)) <= 2:
        return True
    return len(letters) >= 9 and sum(ch in "aeiouy" for ch in letters) / len(letters) < 0.08


def _kind(u, prev="", puzzle=False):
    if is_mash(u) or puzzle == "mash":
        return "key mash", ""
    t = _collapse(u)
    if prev.rstrip().endswith("?") and ASSENT.match(t) and len(t.split()) <= 4:
        return ("no to my offer", "") if NO.match(t) else ("yes to my offer", "")
    if re.search(r"(\.\.\.|…)\W*$", t) and len(t.split()) <= 6 and not t.rstrip().endswith("?"):
        return "unfinished", ""
    if puzzle and PUZZLE.search(t) and len(t.split()) >= 10:
        return "a puzzle", ""
    if GREETONLY.match(t):
        return "a greeting", ""
    if REACT.match(t):
        return "a reaction", ""
    m = _main(u)
    if CONFUSED.match(m) and len(m.split()) <= 7:
        return "confused", ""
    if THANKS.search(m) and len(m.split()) <= 6:
        return "thanks", ""
    if BYE.search(m) and len(m.split()) <= 6:
        return "goodbye", ""
    if HOWRU.search(m):
        return "how I am", ""
    if IDENT.search(m):
        return "about me", ""
    if JOKE.search(m):
        return "a joke request", ""
    if POEM.search(m) and ABILITY.match(m):
        return "can I write poems", ""
    if STORY.search(m):
        return "a story request", ""
    if POEMREQ.search(m) or re.match(r"^\s*(no |nah |just )?(you )?(write|do) (it|the poem|one)\b", m, re.I):
        return "a poem request", _topic(u)
    if CODE.search(m) and ABILITY.match(m):
        return "can I code", ""
    if CODE.search(m):
        return "a code request", _topic(u)
    if HELP.search(m):
        return "wants help", _topic(u)
    if ADVICE.search(m):
        return "wants a suggestion", _topic(u)
    if ASSENT.match(m) and len(m.split()) <= 4:
        return "a short reaction", ""
    if re.match(r"^\s*(what|how) about\b", m, re.I):
        return "wants to talk about", _topic(u)
    if (ABOUT.search(m) or INTO.search(m)) and not m.endswith("?"):
        return "wants to talk about", _topic(u)
    if TELLABOUT.match(m) or m.endswith("?") or re.match(r"^\s*(what|whats|what's|who|where|when|which|why|how|is|are|do|does)\b", m, re.I):
        return "a question", _topic(u)
    if prev.rstrip().endswith("?") and len(m.split()) <= 9 and not m.endswith("?"):
        return "a short answer", _topic(u)
    return "sharing something", _topic(u)


ASKS_MINE = re.compile(r"\b(what|whats|what's|who|where|which|how old|do you (know|remember))\b.*\b(my|me|i)\b|\bwho am i\b|\bhow old am i\b", re.I)
TOPICAL = {"a short answer", "a question", "sharing something", "wants to talk about", "wants help", "wants a suggestion", "a code request"}


def _referent(users, force=False):
    """For a follow-up that says 'it' / 'that' (or a short answer): the topic of the latest earlier user message that had one."""
    last = _main(users[-1])
    if len(users) < 2 or not (force or PRON.search(last)) or len(last.split()) > 14:
        return None
    for u in reversed(users[:-1]):
        k, top = _kind(u)
        if k in TOPICAL and top and not PRON.fullmatch(top.split()[0]) and len(top.split()) <= 8:
            return top
    return None


DONTKNOW = re.compile(r"i don'?t know|you haven'?t (told|said|mentioned)|nothing yet|haven'?t told me", re.I)
SUBJECTIVE = re.compile(r"\b(my|i|me)\b|\bremember\b|\byou (said|told)\b", re.I)


def _remember(users, last, reply):
    """The earlier user clause that this answer draws on. Rules have the real answer at training time, so the memory is the clause that shares words
    with the ANSWER (and the question), not just with the question: "what food did i say i like" -> "i really love falafel"."""
    if len(users) < 2 or not SUBJECTIVE.search(last) or DONTKNOW.search(reply):
        return None
    q = {w for w in W(last) if w not in STOP}
    a = {w for w in W(reply) if w not in STOP and len(w) > 2} - {"you", "your", "said", "told", "name", "favorite"}
    asks_back = bool(ASKS_MINE.search(last) or REMEMBER_Q.search(last))
    best, score = None, 0
    for u in users[:-1]:
        for x in re.split(r"(?<=[.!?])\s+|,\s*|\s+and\s+|\s+but\s+", u):
            words = {w for w in W(x) if w not in STOP}
            sc = 3 * len(a & words) + (len(q & words) if asks_back else 0)
            if sc > score:
                best, score = x.strip(), sc
    return _clip(best, 12).lower() if best else None


# kind -> what they mean ({t} is the user's own key words) and, for a few, what to avoid
MEANS = {
    "a greeting": "they are just saying hello", "thanks": "they are thanking me", "goodbye": "they are leaving", "how I am": "they ask how I am",
    "about me": "they ask who I am", "a joke request": "they want a joke", "a story request": "they want a short story", "can I code": "they ask whether I can code",
    "can I write poems": "they ask whether I can write poems", "a code request": "they want code: {t}", "wants help": "they want help with {t}",
    "wants a suggestion": "they want ideas for {t}", "a short reaction": "they react to what I said", "a reaction": "they are excited or amused",
    "yes to my offer": "they accepted my offer", "no to my offer": "they turned my offer down", "confused": "they did not follow my last reply",
    "wants to talk about": "they want to talk about {t}", "a question": "they ask about {t}", "sharing something": "they are telling me about {t}",
    "a puzzle": "they give me a puzzle to reason through", "key mash": "they typed random or repeated letters", "unfinished": "they have not finished their thought", "a short answer": "they answer my question: {t}", "a poem request": "they want a short poem about {t}",
}
AVOID = {"wants a suggestion": "'how can I help' or 'waiting for a message'", "wants help": "refusing or changing the subject", "a puzzle": "a confident answer I cannot check",
         "a greeting": "talking about a topic they did not raise"}


def plan(users, reply, prev="", puzzle=False):
    """users: the user turns so far (the last is being answered); reply: its answer. Returns 'Thinking: ... Answer: <reply>'."""
    last = users[-1]
    kind, topic = _kind(last, prev, puzzle)
    ref = _referent(users, force=kind in ("a short answer", "unfinished")) if kind in TOPICAL or kind == "unfinished" else None
    t = topic or "that"
    if ref and PRON.search(topic or ""):
        t = ref
    if ref and kind in ("a question", "sharing something", "wants to talk about") and MORE.search(last):
        kind, t = "wants to talk about", ref
    if kind == "a poem request" and not ABOUT.search(_main(last)):                  # "no you write the poem": the subject came earlier
        for u in reversed(users[:-1]):
            a = ABOUT.search(_main(u))
            if a:
                t = _clip(a.group(1) or a.group(2)).lower()
                break
    if kind == "wants a suggestion" and re.search(r"\b(bored|what to do|nothing to do|what do i do|something to do)\b", last, re.I):
        t = "something to do"
    lines = [f"- asks: {MEANS[kind].format(t=t)}"]
    if ref:
        lines.append(f"- about: {ref}")
    rem = _remember(users, last, reply)
    if rem:
        lines.append(f"- remember: {rem}")
    elif DONTKNOW.search(reply) and ASKS_MINE.search(_main(last)):          # only when the honest answer really is "I don't know"
        lines.append("- remember: nothing yet, they have not told me")
    fmt = _format(last)
    if fmt:
        lines.append(f"- format: {fmt}")
    lines.append(f"- key: {_key(reply)}")
    if kind in AVOID:
        lines.append(f"- avoid: {AVOID[kind]}")
    return "Thinking:\n" + "\n".join(lines) + "\nAnswer: " + reply.strip()


_STRIP = re.compile(r"^\s*Thinking:.*?\bAnswer:\s*(.*)$", re.S)


def plain(text):
    m = _STRIP.match(text)
    return m.group(1).strip() if m else text


PLAIN = False                # True: the same examples without plans, for Major 1


def make_examples(conv, rng, puzzle=False):
    """One conversation -> training examples. The reply being learned (the last one, and sometimes one earlier turn) gets a plan; every earlier
    reply is the plain answer. Returns [turns, ...]; the caller masks the loss to the last reply only."""
    idx = [i for i, (r, _) in enumerate(conv) if r == "assistant"]
    if not idx:
        return []
    pick = [idx[-1]] + ([rng.choice(idx[:-1])] if len(idx) > 1 and rng.random() < 0.5 else [])
    out = []
    for j in pick:
        users = [t for r, t in conv[:j] if r == "user"]
        hist = [(r, plain(t) if r == "assistant" else t) for r, t in conv[:j]]
        prev = hist[-2][1] if len(hist) >= 2 else ""
        ans = conv[j][1]
        if PLAIN or ans.lstrip().startswith("Thinking:"):               # worked arithmetic keeps its own format
            out.append(hist + [("assistant", ans)])
        else:
            out.append(hist + [("assistant", plan(users, ans, prev, puzzle))])
    return out


# ---- open-ended "what should I do" prompts (E17b): plain suggestions instead of "waiting for a message"
IDEA_Q = ["what to do {w}", "what should i do {w}", "im bored {w}", "any ideas for {w}", "i have nothing to do {w}", "give me something to do {w}", "what can i do {w}", "suggest something for {w}",
          "uh what to do {w}", "idk what to do {w}", "ideas for {w}?", "what do i do {w}"]
IDEA_W = ["today", "tonight", "this weekend", "on a rainy day", "after school", "this evening", "right now", "tomorrow", "on my day off", "this afternoon"]
IDEA_A = ["How about a walk and a good book?", "You could cook something new, or call a friend you haven't spoken to in a while.", "Try a short walk outside, then some music and a snack.",
          "How about drawing something, or learning one new word in another language?", "You could tidy one small corner of your room, then watch a film you like.",
          "Maybe bake something simple, like cookies. It smells great and tastes better.", "How about a board game with a friend, or a puzzle on your own?",
          "You could write down three things you want to do this month and start with the easiest one.", "Try stretching for ten minutes, then make a nice cup of tea.",
          "How about visiting a park or a museum? It's a relaxing way to spend the time."]


def build_ideas(seed=0, n=700):
    import random
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        q = rng.choice(IDEA_Q).format(w=rng.choice(IDEA_W))
        if "what to do today" == q or q.strip() == "uh what to do today":
            continue                                                                  # the owner's transcript line stays held out
        conv = [("user", q), ("assistant", rng.choice(IDEA_A))]
        if rng.random() < 0.3:
            conv += [("user", rng.choice(["another one", "something else", "more ideas", "ok thanks"])), ("assistant", rng.choice(IDEA_A) if rng.random() < 0.7 else "You're welcome! Have fun.")]
        out.append(conv)
    return out


# ---- puzzles and long reasoning questions: an honest, useful answer instead of a confident wrong one (E17b). The "three switches" puzzle is held out for the test.
PUZ = ["A farmer must take a wolf, a goat and a cabbage across a river in a boat that holds only one of them at a time. The wolf eats the goat and the goat eats the cabbage if left alone. How can the farmer get all three across?",
       "You have two jugs, one holds 3 litres and one holds 5 litres. How can you measure exactly 4 litres of water?",
       "Three people check into a hotel room that costs 30 dollars and each pays 10. Later the clerk returns 5 dollars. Where did the missing dollar go?",
       "A snail climbs 3 metres up a well each day and slides back 2 metres each night. The well is 10 metres deep. How many days until it gets out?",
       "You have 9 coins and one is slightly heavier than the others. You have a balance scale and can use it only twice. How do you find the heavy coin?",
       "Two guards stand at two doors. One door leads to freedom and one to danger. One guard always lies and one always tells the truth. You may ask one question. What do you ask?",
       "There are four people who must cross a bridge at night with one torch. They take 1, 2, 5 and 10 minutes and only two can cross at once. What is the fastest way to get everyone across?",
       "A man is looking at a photo and says: brothers and sisters I have none, but that man's father is my father's son. Who is in the photo?"]
PUZ_SUF = ["", " Explain your reasoning step by step.", " Think step by step.", " Walk me through it step by step.", " Please show your reasoning."]
PUZ_A = ["That's a tricky one, and I'm a very small model, so I could easily get it wrong. A good way in is to write down what you know and what each step changes. Want to go through it together, one step at a time?",
         "Honestly, puzzles like this are hard for me. I'd rather say so than give you a confident wrong answer. Try listing the pieces and the rules first. I can help you think about one small step.",
         "I'm not reliable with multi-step puzzles, so I won't guess. Break it into small steps and check each one. Tell me your first step and I'll tell you what I think."]


def build_puzzles(seed=0, n=320):
    import random
    rng = random.Random(seed)
    return [[("user", rng.choice(PUZ) + rng.choice(PUZ_SUF)), ("assistant", rng.choice(PUZ_A))] for _ in range(n)]


# ---- format rules: "answer using exactly one word", "in one sentence", "yes or no" (E17b). Facts that are not in the owner's tests.
FACTS = [("the capital of italy", "Rome", "The capital of Italy is Rome."), ("the capital of spain", "Madrid", "The capital of Spain is Madrid."), ("the capital of japan", "Tokyo", "The capital of Japan is Tokyo."),
         ("the capital of germany", "Berlin", "The capital of Germany is Berlin."), ("the capital of egypt", "Cairo", "The capital of Egypt is Cairo."), ("the capital of canada", "Ottawa", "The capital of Canada is Ottawa."),
         ("the capital of peru", "Lima", "The capital of Peru is Lima."),
         ("the color of the sky on a clear day", "Blue", "The sky is blue on a clear day."), ("the color of grass", "Green", "Grass is green."), ("the opposite of hot", "Cold", "The opposite of hot is cold."), ("the opposite of up", "Down", "The opposite of up is down."), ("the opposite of big", "Small", "The opposite of big is small."),
         ("the number of days in a week", "Seven", "There are seven days in a week."), ("the number of legs on a spider", "Eight", "A spider has eight legs."), ("the number of months in a year", "Twelve", "There are twelve months in a year."),
         ("the animal that barks", "Dog", "A dog barks."), ("the animal that gives us wool", "Sheep", "Sheep give us wool."),
         ("the planet we live on", "Earth", "We live on planet Earth."), ("the largest ocean", "Pacific", "The largest ocean is the Pacific."), ("the season after winter", "Spring", "Spring comes after winter."),
         ("the day after monday", "Tuesday", "The day after Monday is Tuesday."), ("the first month of the year", "January", "January is the first month of the year."), ("what bees make", "Honey", "Bees make honey."),
         ("what we breathe", "Air", "We breathe air."), ("the language spoken in brazil", "Portuguese", "People in Brazil speak Portuguese."), ("the currency of the uk", "Pound", "The currency of the UK is the pound.")]
Q_FORMS = ["what is {f}", "whats {f}", "tell me {f}", "{f}"]
ONE = ["answer using exactly one word.", "one word only.", "answer in one word.", "just one word please.", "reply with a single word."]
SENT = ["answer in one sentence.", "one short sentence please.", "use exactly one sentence."]
YESNO = [("is the sky blue on a clear day", "Yes"), ("is grass green", "Yes"), ("can a dog bark", "Yes"), ("is ice hot", "No"), ("is a spider an insect", "No"), ("do fish live in water", "Yes"),
         ("is the sun a planet", "No"), ("is a week seven days long", "Yes"), ("can a cow fly", "No"), ("is snow warm", "No")]


def build_formats(seed=0, n=900):
    import random
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        r = rng.random()
        if r < 0.5:
            f, w, sent = rng.choice(FACTS)
            q = rng.choice(Q_FORMS).format(f=f) + rng.choice(["?", "", "?"])
            out.append([("user", q + " " + rng.choice(ONE)), ("assistant", w)])
        elif r < 0.8:
            f, w, sent = rng.choice(FACTS)
            out.append([("user", rng.choice(Q_FORMS).format(f=f) + "? " + rng.choice(SENT)), ("assistant", sent)])
        else:
            q, a = rng.choice(YESNO)
            out.append([("user", q + "? " + rng.choice(["answer yes or no.", "yes or no only.", "just yes or no."])), ("assistant", a)])
    return out


# ---- poems and follow-ups that point back ("teach me more about it", "no you write the poem") (E17c). Topics exclude the owner's test topics.
TOPICS = ["volcanoes", "the ocean", "chess", "cats", "dinosaurs", "the moon", "bread baking", "trains", "football", "rainforests", "robots", "music", "mountains", "painting", "coffee",
          "bees", "the desert", "space travel", "rivers", "birds", "cooking", "bicycles", "snow", "castles", "gardens", "photography", "the stars", "tea", "dragons", "islands",
          "lighthouses", "rain", "butterflies", "the sun", "forests", "pirates", "horses", "fireworks", "libraries", "the seasons"]
POEM_Q = ["write a poem about {x}", "lets write a poem about {x}", "can you write me a poem about {x}", "poem about {x} pls", "i want a short poem about {x}", "write me something rhyming about {x}"]
POEMS = ["{X} are calm and {X} are bright,\nthey fill the day with gentle light.", "I think of {x} when days are long,\nand every thought becomes a song.",
         "Oh {x}, so wonderful and wide,\nyou make me smile with quiet pride.", "{X} in the morning, {x} at night,\nI never tire of such a sight."]
POEM_OFFER = ["Sure! I can write one, or we can build it line by line. Want me to start?", "Happy to! Shall I write it, or would you like to give me the first line?"]
POEM_NO = ["no you write the poem", "you write it", "nah you do it", "just write it yourself", "you write the poem"]
MORE_Q = ["can you teach me more about it?", "tell me more about that", "i want to know more about it", "can you explain it more? rather than saying the general", "more about that pls",
          "what else about it?", "go deeper on it", "teach me more"]
MORE_A = ["Sure! Let's go deeper into {x}. What part interests you most?", "Happy to. There is a lot to say about {x}. Do you want the basics or something specific?",
          "Of course! More about {x}: where to start depends on you. Want an easy first idea?"]
INTRO_Q = ["i want to know about {x}", "nice. i want to know about {x}", "tell me about {x}", "lets talk about {x}", "i like {x}"]
INTRO_A = ["{X} are a great topic! What would you like to know?", "Nice choice! {X} are interesting. Where shall we start?", "I like talking about {x}. What interests you?"]


def build_poems(seed=0, n=420):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        x = rng.choice(TOPICS); X = x[0].upper() + x[1:]
        poem = rng.choice(POEMS).format(x=x, X=X)
        r = rng.random()
        if r < 0.45:
            out.append([("user", rng.choice(POEM_Q).format(x=x)), ("assistant", poem)])
        elif r < 0.75:
            out.append([("user", rng.choice(POEM_Q).format(x=x)), ("assistant", rng.choice(POEM_OFFER)), ("user", rng.choice(POEM_NO)), ("assistant", poem)])
        else:
            out.append([("user", "can you write poems?"), ("assistant", "Yes, short ones! What should it be about?"), ("user", x), ("assistant", poem)])
    return out


def build_followups(seed=0, n=520):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        x = rng.choice(TOPICS); X = x[0].upper() + x[1:]
        conv = [("user", rng.choice(INTRO_Q).format(x=x)), ("assistant", rng.choice(INTRO_A).format(x=x, X=X))]
        if rng.random() < 0.4:
            conv += [("user", rng.choice(["ok", "cool", "thanks"])), ("assistant", rng.choice(["Glad you like it! Anything specific?", "Nice! What else would you like to know?"]))]
        conv += [("user", rng.choice(MORE_Q)), ("assistant", rng.choice(MORE_A).format(x=x))]
        out.append(conv)
    return out


# ---- the rare kinds (thanks, goodbye, how are you, jokes, who are you, can you code, ...) with many phrasings, so each label has real data (E17c)
SMALL_Q = {
    "thanks": (["thanks", "thank you!", "thx", "thanks a lot", "ok thanks", "thank you so much", "cheers", "ty", "appreciate it", "thanks, that helps"],
               ["You're welcome! Anything else?", "Anytime! Let me know if you want to chat more.", "Glad I could help!", "No problem at all!"]),
    "goodbye": (["bye", "goodbye!", "see you later", "gtg", "gotta go", "good night", "talk to you later", "cya", "bye for now", "i have to go now"],
                ["Goodbye! Talk to you soon.", "Bye! Have a great day.", "See you later! Take care.", "Good night! Sleep well."]),
    "how I am": (["how are you?", "how are you doing today?", "hows it going", "how r u", "how have you been?", "you doing ok?", "hey how are you", "how is your day?"],
                 ["I'm good, thank you! How are you?", "Doing well, thanks for asking! How about you?", "I'm fine! What about you?", "Pretty good! How is your day going?"]),
    "about me": (["who are you?", "what are you?", "what is your name?", "tell me about yourself", "who made you?", "are you a robot?", "are you human?", "what should i call you?", "introduce yourself"],
                 ["I'm Major, a small chat model that can run on a tiny chip. What's on your mind?", "My name is Major. I'm a very small language model, happy to chat. What would you like to talk about?",
                  "I'm Major, a tiny chat model. I'm not human, but I like to chat!"]),
    "a joke request": (["tell me a joke", "got any jokes?", "make me laugh", "say something funny", "joke please", "know any puns?", "i want to hear a joke", "hit me with a joke"],
                       ["Why did the bicycle fall over? It was two tired.", "What do you call a sleeping bull? A bulldozer!", "Why don't eggs tell jokes? They'd crack each other up.",
                        "What do you call fake spaghetti? An impasta!", "Why did the scarecrow win an award? He was outstanding in his field."]),
    "can I code": (["can you code?", "do you know how to program?", "can you write code?", "are you good at coding?", "can you program in python?", "do you code?", "can u write programs"],
                   ["No, I can't write code reliably. I'm a very small chat model, so I'd rather say so than hand you something broken. I can explain an idea in plain words, though.",
                    "Not really. Code isn't something I do well. I can chat, answer simple questions and tell a short story.", "I'm not good at programming, sorry. I can explain what a program does in simple words if that helps."]),
    "a code request": (["write a python function to add two numbers", "make me a website in html", "write a javascript loop", "code a calculator for me", "write a sql query to count rows", "create a snake game"],
                       ["I'm not able to write working code, and I don't want to give you something broken. A search or a coding helper will do better. Want a plain-words explanation instead?",
                        "Code is outside what I do well, sorry. I can explain the idea in simple words if you like."]),
    "can I write poems": (["can you write poems?", "do you write poetry?", "can you make a poem?", "are you able to write a haiku?"],
                          ["Yes, short ones! What should it be about?", "I can try a short poem. What topic would you like?"]),
    "wants help": (["can you help me with my homework?", "i need help with my homework", "help me study", "can you help me plan a trip?", "can you help me with something?", "i need some help"],
                   ["Sure! What subject is it? I can explain ideas in plain words, though I can't do it for you.", "Happy to help. What are you working on?", "Of course. Tell me what you need and I'll do my best."]),
}


def build_smalltalk(seed=0, n=1500):
    rng = random.Random(seed)
    kinds = list(SMALL_Q)
    out = []
    for _ in range(n):
        qs, as_ = SMALL_Q[rng.choice(kinds)]
        out.append([("user", rng.choice(qs)), ("assistant", rng.choice(as_))])
    return out


# ---- questions about the user with nothing said before: the honest answer, not an invented one (E18)
UNK = [("whats my name?", "name"), ("what is my name", "name"), ("who am i?", "name"), ("do you know my name?", "name"), ("can you remember my name", "name"), ("what's my name again", "name"),
       ("where do i live?", "place"), ("do you know where i live", "place"), ("what city am i in?", "place"),
       ("what's my favorite color?", "fav"), ("what is my favorite food", "fav"), ("whats my favorite animal?", "fav"), ("do you know my favorite song", "fav"), ("what's my favorite sport?", "fav"),
       ("how old am i?", "age"), ("what do i do for work?", "job"), ("what is my job", "job"), ("do you know what i do for a living", "job"),
       ("what's my dog's name?", "pet"), ("what is my cat called", "pet"), ("what did i tell you earlier?", "told")]
UNK_A = {"name": ["I don't know your name yet. What should I call you?", "You haven't told me your name yet. What is it?", "I don't know it yet. Tell me and I'll remember it for this chat."],
         "place": ["I don't know where you live. You haven't told me yet.", "You haven't said where you live yet. Where are you?"],
         "fav": ["I don't know that yet. You haven't told me. What is it?", "You haven't told me yet. What's your favorite?"],
         "age": ["I don't know how old you are. You haven't told me.", "You haven't said your age yet, and I can't guess it."],
         "job": ["I don't know yet. You haven't told me what you do. What is it?", "You haven't said what you do for work. Tell me about it?"],
         "pet": ["I don't know yet. You haven't told me about your pet. What's its name?", "You haven't mentioned a pet yet. Do you have one?"],
         "told": ["We've only just started, so you haven't told me anything yet. What would you like to share?", "Nothing yet. This chat is new. What's on your mind?"]}
BEFORE = [[], [], [("user", "tell me a joke"), ("assistant", "Why did the bicycle fall over? It was two tired.")], [("user", "hi"), ("assistant", "Hey! What's up?")],
          [("user", "what is the capital of italy"), ("assistant", "The capital of Italy is Rome.")], [("user", "i like pizza"), ("assistant", "Pizza is great. What toppings do you like?"), ("user", "cheese"), ("assistant", "Classic. Do you make it at home?")]]


def build_unknown(seed=0, n=700):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        q, k = rng.choice(UNK)
        pre = rng.choice(BEFORE)
        if k in ("fav",) and pre and "pizza" in pre[0][1]:
            pre = []                                                                # "i like pizza" would make a favorite food answerable
        out.append(list(pre) + [("user", q), ("assistant", rng.choice(UNK_A[k]))])
    return out


# ---- requests split over two sentences ("i needa you to help me with code. can ya do it?") (E19)
SPLIT_CODE = ["i needa you to help me with code", "i need help with my code", "i want you to write a python script", "need you to fix my javascript", "i have to make a website", "i gotta write a function",
              "help me with my programming homework", "i need a sql query", "my code is broken", "i want to build an app"]
SPLIT_ASK = ["can ya do it?", "can you do it?", "can u help?", "is that ok?", "can you do that for me?", "you able to do that?", "will you?"]
SPLIT_A = ["I'm not good at code, sorry. I'm a very small chat model, so I'd likely give you something broken. I can explain an idea in plain words, though.",
           "Honestly, no. Code isn't something I can do reliably. A coding helper or a search will do much better. Want a plain-words explanation?",
           "I can't write or fix code reliably. I can talk through what it should do, if that helps."]
LEADIN = ["", "", "yo ", "hey ", "so ", "uh "]
BEFORE_CODE = [[], [("user", "hi"), ("assistant", "Hey! What's up?")], [("user", "yo bro"), ("assistant", "Hey! What's up?"), ("user", "can you help me with something?"), ("assistant", "Sure thing! What do you need help with?")]]


def build_split(seed=0, n=500):
    rng = random.Random(seed)
    return [list(rng.choice(BEFORE_CODE)) + [("user", rng.choice(LEADIN) + rng.choice(SPLIT_CODE) + ". " + rng.choice(SPLIT_ASK)), ("assistant", rng.choice(SPLIT_A))] for _ in range(n)]


# ---- user-style augmentation: people do not all type like the teacher's users (E19). Only USER turns change; replies are untouched.
SLANG = {"you": "u", "are": "r", "your": "ur", "please": "pls", "thanks": "thx", "because": "cuz", "what": "wat", "going to": "gonna", "want to": "wanna", "i am": "im", "do not": "dont", "i don't know": "idk",
         "really": "rly", "though": "tho", "about": "abt"}
FORMAL = ["I would like to ask: ", "Quick question. ", "Could you tell me, ", "I was wondering, ", "Excuse me, "]
CASUAL = ["ok so ", "yo ", "so like ", "btw ", "lowkey ", "ngl ", "bro "]


def _typo(w, rng):
    i = rng.randrange(1, len(w) - 2)
    return w[:i] + w[i + 1] + w[i] + w[i + 2:] if rng.random() < 0.5 else w[:i] + w[i + 1:]


def _restyle_one(text, style, keep, rng):
    t = text
    if style == "cased":
        t = re.sub(r"\bi\b", "I", t)
        t = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), t)
        if t and t[-1].isalnum():
            t += "?" if re.match(r"(?i)^(what|who|where|why|how|can|do|is|are|did)\b", t) else "."
    elif style == "caps":
        t = t.upper()
    elif style == "bare":
        t = re.sub(r"[.,!?']", "", t.lower())
    elif style == "slang":
        for a, b in SLANG.items():
            if rng.random() < 0.75:
                t = re.sub(rf"\b{a}\b", b, t, flags=re.I)
    elif style == "typo":
        words = t.split()
        idx = [i for i, w in enumerate(words) if len(w) >= 5 and w.isalpha() and w.islower() and w not in keep]
        for i in rng.sample(idx, min(len(idx), 1 + (len(words) > 10))):
            words[i] = _typo(words[i], rng)
        t = " ".join(words)
    elif style == "formal":
        t = rng.choice(FORMAL) + _restyle_one(t, "cased", keep, rng)
    elif style == "casual":
        t = rng.choice(CASUAL) + t
    return t


def restyle(conv, rng, p=0.55):
    """With probability p, give this conversation's user one consistent way of typing. Words the replies copy are never mistyped."""
    if rng.random() >= p:
        return conv
    style = rng.choices(["cased", "bare", "slang", "typo", "casual", "formal", "caps"], weights=[34, 16, 16, 14, 10, 6, 4])[0]
    keep = {w for r, t in conv if r == "assistant" for w in W(t)}
    return [(r, _restyle_one(t, style, keep, rng) if r == "user" else t) for r, t in conv]


# ---- polish (E19): fix what the owner's transcripts showed, in every source
GREET_OK = ["Hey! What's up?", "Hi! How's it going?", "Hello! What's on your mind?", "Hey there! How are you doing?", "Hi! What would you like to chat about?"]
ASKS_ME = re.compile(r"\b(do you|are you|your|who are you|what are you|you like|you have)\b", re.I)
DISCLAIM = re.compile(r"i'?m (major, )?a (very )?(small|tiny) (language )?model, so i don'?t", re.I)


def polish(conv, rng):
    """Plain greetings stay about the greeting (no parks), and a topic request is not answered with a disclaimer."""
    out, user = [], ""
    for role, text in conv:
        if role == "user":
            user = text
        elif GREETONLY.match(_collapse(user)):
            text = rng.choice(GREET_OK)
        elif DISCLAIM.search(text) and not ASKS_ME.search(user):
            text = rng.choice(["Sounds fun! What do you like about it?", "Sure, let's talk about it. What's on your mind?", "Nice! Tell me more about it."])
        out.append((role, text))
    return out


CHAT_ABOUT_Q = ["let us chat about {t}", "lets chat about {t}", "can we talk about {t}?", "i want to chat about {t}", "Let's discuss {t}.", "talk to me about {t}", "can we chat about {t}", "i wanna talk about {t}"]
CHAT_ABOUT_A = ["Sure, let's talk about {t}. What do you like about it?", "{T} it is! What got you interested?", "Happy to. What's on your mind about {t}?", "Okay, {t}! Where would you like to start?"]
CHAT_TOPICS = TOPICS + ["movies", "games", "sports", "travel", "animals", "weekend plans", "books", "cars", "fashion", "school", "work", "dreams", "holidays", "plants", "art", "history", "weather", "friends"]


def build_chatabout(seed=0, n=900):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        t = rng.choice(CHAT_TOPICS)
        out.append([("user", rng.choice(CHAT_ABOUT_Q).format(t=t)), ("assistant", rng.choice(CHAT_ABOUT_A).format(t=t, T=t[0].upper() + t[1:]))])
    return out


UNF_Q = ["uhm so you see...", "well...", "so um...", "hmm so...", "wait...", "i mean...", "so basically...", "ok so like...", "the thing is...", "so yesterday i...", "uh, i was gonna...", "you know how...",
         "so my friend...", "i kind of...", "um, can i...", "so there's this...", "and then...", "hold on...", "so i've been...", "it's just..."]
UNF_ANS = ["Take your time. What were you going to say?", "No rush! Go on, I'm listening.", "Sure, take your time. What's on your mind?", "I'm listening. What were you about to say?", "Go ahead, I'm here."]


def build_unfinished(seed=0, n=600):
    rng = random.Random(seed)
    pre = [[], [("user", "hey"), ("assistant", "Hey! What's up?")], [("user", "i like painting"), ("assistant", "Painting is a nice hobby. What do you paint?")],
           [("user", "can i tell you something?"), ("assistant", "Of course. I'm listening.")]]
    return [list(rng.choice(pre)) + [("user", rng.choice(UNF_Q)), ("assistant", rng.choice(UNF_ANS))] for _ in range(n)]


CAPS = [("France", "Paris"), ("Italy", "Rome"), ("Spain", "Madrid"), ("Japan", "Tokyo"), ("Germany", "Berlin"), ("Egypt", "Cairo"), ("Canada", "Ottawa"), ("Peru", "Lima"), ("Brazil", "Brasilia"),
        ("China", "Beijing"), ("India", "New Delhi"), ("Russia", "Moscow"), ("Australia", "Canberra"), ("the United States", "Washington, D.C."), ("the United Kingdom", "London"), ("Mexico", "Mexico City"),
        ("Argentina", "Buenos Aires"), ("Portugal", "Lisbon"), ("Switzerland", "Bern"), ("Belgium", "Brussels"), ("Turkey", "Ankara"), ("Thailand", "Bangkok"), ("Malaysia", "Kuala Lumpur"),
        ("the Philippines", "Manila"), ("South Korea", "Seoul"), ("Kenya", "Nairobi"), ("Nigeria", "Abuja"), ("Morocco", "Rabat"), ("New Zealand", "Wellington"), ("Colombia", "Bogota"),
        ("Ukraine", "Kyiv"), ("Romania", "Bucharest"), ("Iran", "Tehran"), ("Iraq", "Baghdad"), ("Saudi Arabia", "Riyadh"), ("Pakistan", "Islamabad"), ("Bangladesh", "Dhaka"), ("Iceland", "Reykjavik")]
CAP_Q = ["what is the capital of {c}", "whats the capital of {c}?", "capital of {c}?", "tell me the capital of {c}", "do you know the capital of {c}?", "which city is the capital of {c}"]
CAP_ONE = [" answer using exactly one word.", " one word only.", " answer in one word.", " just the city please."]


def build_capitals(seed=0, n=3000):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        c, city = rng.choice(CAPS)
        q = rng.choice(CAP_Q).format(c=c.lower() if rng.random() < 0.7 else c)
        if rng.random() < 0.3:
            out.append([("user", q + ("" if q.endswith("?") else "?") + rng.choice(CAP_ONE)), ("assistant", city)])
        else:
            out.append([("user", q), ("assistant", rng.choice([f"The capital of {c} is {city}.", f"It's {city}.", f"{city} is the capital of {c}."]))])
    return out


POEM_SUBJ = ["a brave robot", "a lonely astronaut", "a boy on a flying bike", "a city on the moon", "a girl and her kite", "a sleepy dragon", "a tiny spaceship", "an old tree", "a lost puppy", "the night sky"]
POEM_LINES = ["Here is one about {s}:\nBeneath a sky of silver light,\n{S} wanders through the night.", "Here you go:\n{S} looked up and saw a star,\nand wondered how it got so far.",
              "A short one about {s}:\nSo small, so bright, so full of cheer,\n{s} makes the dark feel clear."]


def build_poems2(seed=0, n=500):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        x = rng.choice(POEM_SUBJ)
        poem = rng.choice(POEM_LINES).format(s=x, S=x[0].upper() + x[1:])
        r = rng.random()
        if r < 0.4:
            out.append([("user", rng.choice(POEM_Q).format(x=x)), ("assistant", poem)])
        else:
            out.append([("user", rng.choice(POEM_Q).format(x=x)), ("assistant", rng.choice(POEM_OFFER)), ("user", rng.choice(POEM_NO)), ("assistant", poem)])
    return out


# ---- keyboard spam (E19): a held key or random typing gets a light, honest reply
MASH_A = ["Looks like a key got stuck! What did you want to say?", "That's a lot of letters! What's up?", "I couldn't read that one. Could you type it again?", "Ha, your keyboard had fun there. What can I do for you?"]


def build_mash(seed=0, n=700):
    rng = random.Random(seed)
    keys = "abcdefghijklmnopqrstuvwxyz"
    rows = ["asdfghjkl", "qwertyuiop", "zxcvbnm", "sdfjkl", "fjdkslaf"]
    pre = [[], [], [("user", "hi"), ("assistant", "Hey! What's up?")], [("user", "tell me a joke"), ("assistant", "Why did the bicycle fall over? It was two tired.")]]
    out = []
    while len(out) < n:
        r = rng.random()
        if r < 0.45:
            text = rng.choice(keys) * rng.randint(8, 40)
        elif r < 0.7:
            text = "".join(rng.choice(rows)[: rng.randint(4, 9)] for _ in range(rng.randint(1, 3)))
        elif r < 0.85:
            a, b = rng.sample(keys, 2)
            text = "".join(rng.choice((a, b)) for _ in range(rng.randint(8, 20)))
        else:
            text = "".join(rng.choice("bcdfghjklmnpqrstvwxz") for _ in range(rng.randint(9, 18)))
        if rng.random() < 0.2:
            text = text.upper()
        if is_mash(text):
            out.append(list(rng.choice(pre)) + [("user", text), ("assistant", rng.choice(MASH_A))])
    return out


# ---- second polish round (E19b): doubt, introductions, who-are-you after a greeting, "sure", homework help
DOUBT_Q = ["are you sure?", "really?", "r u sure", "is that right?", "you sure about that?", "are u sure", "wait, really?", "is that true?", "sure?", "for real?"]
DOUBT_BASE = [("hi! what is your name?", "My name is Major. I'm a small chat model.", "Yes, my name is Major."),
              ("who are you?", "I'm Major, a small chat model.", "Yes, I'm Major, a small chat model."),
              ("what is the capital of japan", "The capital of Japan is Tokyo.", "Yes, the capital of Japan is Tokyo."),
              ("what is the capital of france", "The capital of France is Paris.", "Yes, it's Paris."),
              ("how many days are in a week", "There are seven days in a week.", "Yes, there are seven days in a week."),
              ("can you write code?", "Not really. Code isn't something I do well.", "Yes, I'm sure. Code isn't something I do well."),
              ("is grass green", "Yes, grass is green.", "Yes, grass is green."),
              ("what do bees make", "Bees make honey.", "Yes, bees make honey.")]


def build_doubt(seed=0, n=700):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        q, a, confirm = rng.choice(DOUBT_BASE)
        hedge = rng.choice(["", "", " I can be wrong sometimes, so check anything important.", " I think so, anyway."])
        out.append([("user", q), ("assistant", a), ("user", rng.choice(DOUBT_Q)), ("assistant", confirm + hedge)])
    return out


NAMES_I = ["Maya", "Leo", "Hana", "Marcus", "Elif", "Diego", "Noor", "Finn", "Ada", "Kofi", "Mei", "Arjun", "Clara", "Yusuf", "Ines", "Theo", "Zara", "Pablo", "Ingrid", "Kenji", "Amara", "Luca"]
JOBS_I = ["teacher", "researcher", "student", "designer", "builder", "baker", "driver", "writer", "gardener", "engineer", "artist", "librarian", "mechanic", "photographer", "vet", "barista"]
INTRO_FORMS = ["hi i'm {n}", "my name is {n}", "i'm {n}, i work as a {j}", "oh nice to meet you major! i'm a {j} named {n}", "hey, {n} here. i'm a {j}", "im {n} and im a {j}", "call me {n}"]


def build_intros(seed=0, n=900):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        name, job, form = rng.choice(NAMES_I), rng.choice(JOBS_I), rng.choice(INTRO_FORMS)
        user = form.format(n=name, j=job)
        if "{j}" in form:
            a = rng.choice([f"Nice to meet you, {name}! What's it like being a {job}?", f"Hi {name}! A {job}, nice. What are you working on?", f"Good to meet you, {name}. How is life as a {job}?"])
        else:
            a = rng.choice([f"Nice to meet you, {name}! What's on your mind?", f"Hi {name}! How are you doing?"])
        conv = [("user", user), ("assistant", a)]
        if rng.random() < 0.4:
            conv += [("user", "whats my name?"), ("assistant", f"Your name is {name}.")]
        out.append(conv)
    return out


HELLOS = ["hi", "yo", "hey", "hello", "yo bro", "sup", "hiya"]
WHO = ["who are you?", "what are you?", "who is major?", "yooo who is major?", "wait who are you", "whats your name?", "who r u", "tell me who you are"]
WHO_A = ["I'm Major, a small chat model. What would you like to talk about?", "I'm Major! I'm a tiny chat model that can run on a small chip.", "My name is Major. I'm a very small language model, happy to chat."]
YES = ["sure", "Sure", "yes", "yeah ok", "okay", "yep", "sure thing", "ok go on"]
OFFER = [("Want to hear a joke?", "Why did the scarecrow win an award? He was outstanding in his field."), ("Want to talk about something?", "Great! What's something you enjoyed this week?"),
         ("Should I suggest something to do?", "How about a short walk, then a good book?"), ("Want a fun fact?", "Octopuses have three hearts.")]
HW_Q = ["can you help me with something?", "can you help me with my homework?", "what about doing my homework?", "help me with my homework", "i have homework, can you help", "can you help me study?", "i need help with something"]


def build_basics(seed=0, n=1200):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        r = rng.random()
        hello = [("user", rng.choice(HELLOS)), ("assistant", rng.choice(GREET_OK))]
        if r < 0.35:
            q = rng.choice(WHO)
            out.append((hello if rng.random() < 0.6 and not q.startswith("yooo") else []) + [("user", q), ("assistant", rng.choice(WHO_A))])
        elif r < 0.65:
            offer, give = rng.choice(OFFER)
            out.append([hello[0], ("assistant", offer), ("user", rng.choice(YES)), ("assistant", give)])
        else:
            q = rng.choice(HW_Q)
            if "homework" in q or "study" in q:
                a = rng.choice(["Sure, I can explain ideas in plain words, though I can't do it for you. What subject is it?", "Happy to help you think it through. What's the homework about?"])
            else:
                a = rng.choice(["Sure! What do you need help with?", "Of course. What is it?"])
            out.append((hello if rng.random() < 0.4 else []) + [("user", q), ("assistant", a)])
    return out
