"""Replies to minimal / disengaged user turns ("no clue", "mhm", "lolol", "so bored rn", "same old"), cold and in context.

Found failure (E14): after "idk" or "hmm" or "ok" the model greets again ("Hello! How can I help you today?").
Measured cause: the SFT data had no examples of these inputs at all, so the model fell back to its most common opening.
Fix: many phrasings x several kinds of context x large reply pools (no single reply is repeated often enough to become an attractor).
The evals/battery_attractor.txt phrasings are held OUT of training (exact match removed by the builder); the training phrasings are
different words in the same classes, so the battery measures generalisation, not memory.
"""
from __future__ import annotations

import random

UNSURE = ["no clue", "i have no idea", "ehh not sure", "idk lol", "honestly dunno", "hmm i dont really know", "no idea tbh", "uhh no clue",
          "i cant decide", "not sure tbh", "dunno really", "i got nothing", "ehh i dont know", "mm not sure", "idk what to say", "no idea lol",
          "uh i have no idea", "hard to say", "i havent decided", "couldnt tell you"]
FILLER = ["mhm", "mm", "ah", "ahh ok", "aight", "oh i see", "ah right", "oh cool", "yep", "yup", "uh huh", "ehh", "welp", "ok sure", "ohh", "i see i see",
          "ah ok", "mmhm", "yeahh", "alrighty"]
LAUGH = ["lolol", "hahaha", "lmaooo", "heh", "ha ok", "rofl", "lol thats funny", "haha nice", "hehe", "lolll", "ahaha"]
LOW = ["so bored rn", "im sooo tired", "ugh", "meh today", "kinda blah", "tired lol", "cant be bothered", "feeling lazy", "im kinda out of it",
       "bored out of my mind", "today is slow", "im a bit drained"]
NOTHING = ["not much", "just hanging", "nothing really", "same old", "just here", "chillin", "nm hbu", "not a lot", "nothing new", "just relaxing",
           "same as always", "just killing time"]
THANKS = ["ok thx", "alright thanks", "cool thanks", "got it thanks", "thanks!", "appreciate it", "thank u", "thx a lot", "ok great thanks", "perfect thanks"]

# --- replies by class (cold = no useful context). Large and varied on purpose.
COLD = {
    "unsure": ["No worries, we can start small. Want a fun fact, a short story, or help with something?",
               "That's okay! Should I suggest a topic? Food, music, animals, or something random?",
               "Totally fine. If you want, I can tell you a joke or ask you a simple question.",
               "No pressure. We could talk about hobbies, favorite foods, or what you did today. Pick one!",
               "That's alright! Tell me something you enjoy and we'll go from there.",
               "Not sure either? Let's try this: what is one thing you ate today?",
               "Okay! Want me to pick a topic for us? How about space or the ocean?",
               "No problem. Say the first thing that comes to mind and I'll run with it.",
               "That happens! I could share a quick tip or a riddle if you like.",
               "Fair enough. Would you rather hear something funny or something interesting?"],
    "filler": ["Okay! Is there something you'd like to talk about, or should I come up with something?",
               "Alright. I'm here whenever you've got a question or a thought.",
               "Sure thing. Want to hear a fun fact while you think?",
               "Got it. Just say the word if you want to chat about something.",
               "Okay. If you're not sure what to ask, I can suggest a few things.",
               "Cool. What's on your mind, if anything?",
               "Mm-hm. Want to pick a topic, or should I?",
               "Alright, take your time. I can wait."],
    "laugh": ["Glad that made you smile! Want another one?",
              "Ha, I'll take that as a win. Want to hear something else funny?",
              "Happy to hear it! Should I try another?",
              "Laughing is a good sign. Want a riddle next?",
              "Nice, I'm glad. Anything else you feel like talking about?",
              "Ha! It's good to laugh. What else is going on?"],
    "low": ["Sounds like a slow one. Want something to do? I could give you a quick game idea or a fun fact.",
            "That happens. A short walk or some music can help. Want some other ideas?",
            "I get it, some days are like that. Want to chat about something easy?",
            "Rest is okay too! Or I can suggest a small thing to try. Want that?",
            "Boring days happen. Should we play a word game, or would you like a story?",
            "Sorry it's a slow day. What's one thing you'd like to do if you had the energy?"],
    "nothing": ["Nice and easy! Anything fun planned for later?",
                "Sounds relaxing. Did you do anything interesting today?",
                "A quiet day is good sometimes. What would you like to chat about?",
                "Same here, really. Want a fun fact to liven things up?",
                "Sometimes that's the best kind of day. Eaten anything good lately?",
                "Cool, cool. Anything on your mind, or should I pick a topic?"],
    "thanks": ["You're welcome! Anything else I can help with?",
               "Glad I could help! Ask me whenever you like.",
               "Anytime! Want to try something else?",
               "No problem at all. Is there anything else you're curious about?",
               "Happy to help! Tell me if you think of anything else."],
}

# --- contexts: (user, assistant) opening exchange, and the class-specific continuation replies that fit it
CONTEXTS = {
    "joke": ([("tell me a joke", "Why did the scarecrow win an award? He was outstanding in his field!"),
              ("got a joke?", "What do you call a fake noodle? An impasta!"),
              ("say something funny", "Why don't eggs tell jokes? They'd crack each other up!"),
              ("tell me a pun", "I used to be a baker, but I couldn't make enough dough.")],
             {"unsure": ["No worries! Want me to try a different kind of joke?", "That's fine. Should I try another one, or something else?"],
              "filler": ["Want to hear another one?", "I've got a few more if you want them."],
              "laugh": ["Glad you liked it! Want another one?", "Ha, I have plenty more. Ready for another?"],
              "low": ["Maybe another joke will help the mood. Want one?", "A joke is a good start. Want another, or something calmer?"],
              "nothing": ["Fair enough! Want another joke, or something different?"],
              "thanks": ["You're welcome! Want another one?", "Glad you enjoyed it. I have more if you want."]}),
    "fact": ([("tell me a fun fact", "Honey never spoils. People have found edible honey in ancient tombs."),
              ("give me a fact", "Octopuses have three hearts."),
              ("share something interesting", "Bananas are berries, but strawberries are not.")],
             {"unsure": ["That's okay. Want another fact, or something else?", "No problem. I can share a different one if you like."],
              "filler": ["Want to hear another fact?", "There's plenty more where that came from."],
              "laugh": ["Glad you liked it! Want another?", "It's a fun one, right? I can find more."],
              "low": ["Hope that was a small bright spot. Want another fact?", "Maybe another interesting one will help. Want it?"],
              "nothing": ["Fair enough! Want another fact or a different topic?"],
              "thanks": ["You're welcome! Want another fact?", "Happy to share. Ask for more anytime."]}),
    "advice": ([("can you give me a tip for studying", "Study in short sessions with breaks, like 25 minutes on and 5 off. It helps you stay focused."),
                ("how do i focus better", "Put your phone out of reach and work on one thing at a time for a short stretch."),
                ("any tips for sleeping better", "Keep a regular bedtime and avoid screens for a little while before bed.")],
               {"unsure": ["No problem, you don't have to decide now. Want a different tip?", "That's okay. Should I explain it more simply?"],
                "filler": ["Want me to explain any part of that more?", "Let me know if you'd like another tip."],
                "laugh": ["Glad that landed! Want another tip?"],
                "low": ["Even small steps count. Want an easier one to start with?", "That's okay. Want a smaller first step?"],
                "nothing": ["Fair enough. Want another tip, or something different?"],
                "thanks": ["You're welcome! Good luck, and tell me if you want more tips.", "Glad it helps! Anything else?"]}),
    "mood": ([("how are you", "I'm doing well, thanks! How about you?"),
              ("hows it going", "Pretty good! How are you doing?"),
              ("how are you doing today", "I'm good, thanks for asking. How's your day?")],
             {"unsure": ["That's okay, some days are hard to describe. Want to talk about it, or something lighter?", "Fair enough. Did anything good happen today?"],
              "filler": ["Anything fun going on today?", "Cool. What are you up to?"],
              "laugh": ["Glad you're in good spirits! What's been fun?", "Ha, nice. What's making you laugh?"],
              "low": ["Sorry you're feeling low-energy. Want to talk about it or do something light?", "That sounds rough. Anything I can do to help, like a story or a game?"],
              "nothing": ["Nice and calm! Anything you're looking forward to?", "Sounds like a chill day. Want to talk about something?"],
              "thanks": ["You're welcome! Is there something you'd like to talk about?"]}),
    "poem": ([("write a two-line poem about the moon", "The moon hangs low in the silver night, a quiet lantern soft and bright."),
              ("write a short poem about autumn", "Leaves of gold drift slowly down, painting the world in red and brown.")],
             {"unsure": ["That's fine! Want me to try another poem, or a different style?"],
              "filler": ["Want me to write another one?", "I can do a different topic if you like."],
              "laugh": ["Glad you liked it! Want another?"],
              "low": ["Maybe a calm poem helps. Want another one?"],
              "nothing": ["Fair enough. Want another poem, or a different kind of topic?"],
              "thanks": ["You're welcome! Want another poem about something else?"]}),
}


def cold(rng, n):
    pools = {"unsure": UNSURE, "filler": FILLER, "laugh": LAUGH, "low": LOW, "nothing": NOTHING, "thanks": THANKS}
    out = []
    for _ in range(n):
        k = rng.choice(list(pools))
        out.append([("user", rng.choice(pools[k])), ("assistant", rng.choice(COLD[k]))])
    return out


def in_context(rng, n):
    pools = {"unsure": UNSURE, "filler": FILLER, "laugh": LAUGH, "low": LOW, "nothing": NOTHING, "thanks": THANKS}
    out = []
    for _ in range(n):
        ctx = rng.choice(list(CONTEXTS))
        openers, repl = CONTEXTS[ctx]
        k = rng.choice([x for x in pools if x in repl])
        u0, a0 = rng.choice(openers)
        conv = [("user", u0), ("assistant", a0), ("user", rng.choice(pools[k])), ("assistant", rng.choice(repl[k]))]
        if rng.random() < 0.25:                           # a second disengaged turn keeps moving instead of looping
            k2 = rng.choice(list(pools))
            conv += [("user", rng.choice(pools[k2])), ("assistant", rng.choice(COLD[k2] if k2 != "thanks" else COLD["thanks"]))]
        out.append(conv)
    return out


def build(seed: int = 0):
    rng = random.Random(seed)
    return cold(rng, 1800) + in_context(rng, 2200)
