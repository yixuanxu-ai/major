"""Accepting an offer and continuing an activity (E14).  Found in a user transcript:
  assistant: "Want me to suggest something?"  user: "uh, sure!"  ->  "That's okay! We can figure it out together."  (ignores the offer)
  user: "uhm am thinking about writing a poem" -> "Oops, my bad. Want me to have another go?"  (apology repair fired on a plain statement)
Fix: the assistant makes an offer, the user accepts it in many ways, and the assistant DELIVERS; plus plain activity statements get an
engaged follow-up question, never an apology. Apologies stay tied to explicit complaints (identity.repairs)."""
from __future__ import annotations

import random

ACCEPT = ["sure", "uh sure!", "yes please", "ok go ahead", "yeah why not", "sure thing", "yes", "yeah", "go for it", "please do", "uh yeah that would help", "ok sure", "yea go on",
          "mhm yes", "sounds good", "yep do it", "alright go ahead", "sure why not"]
# offer kind -> (assistant offer lines, deliveries)
OFFERS = {
    "suggest": (["No worries, take your time. Want me to suggest something?", "Want me to suggest a few ideas?", "I can suggest something if you like."],
                ["Here are a few ideas: read a short poem, write four lines about what you see, or learn a new word. Which sounds best?",
                 "How about this: pick one small thing you enjoy and tell me about it. Or I can give you a fun fact. Your choice!",
                 "Try one of these: draw something from memory, make up a short story, or ask me a question about anything. Which one?"]),
    "poem": (["Want me to write you a short poem?", "Should I write a little poem about it?"],
             ["Here you go: The night is wide, the stars are small, and every one is shining for all.",
              "Okay: A quiet wave rolls up the shore, then turns around and comes back for more.",
              "Try this: The morning light spills warm and slow, and wakes the world with a gentle glow."]),
    "fact": (["Want to hear a fun fact?", "I can share a fun fact about that. Want one?"],
             ["Here's one: a day on Venus is longer than its year.", "Fun fact: octopuses have three hearts and blue blood.",
              "Here's a good one: honey never spoils, even after thousands of years."]),
    "story": (["Want me to tell you a short story?", "Should I tell you a quick story?"],
              ["Once there was a little robot who wanted to learn to sing. It practiced every night until the stars joined in.",
               "A tiny fox found a lantern in the woods. It carried the light home and everyone in the forest slept well."]),
    "joke": (["Want to hear a joke?", "Should I try a joke to lighten things up?"],
             ["Why did the bicycle fall over? Because it was two tired!", "What do you call a sleeping bull? A bulldozer!"]),
    "retry": (["Sorry about that. Want me to try again?", "My mistake. Should I give it another go?"],
              ["Okay, let me try again. What would you like to talk about or ask?", "Alright, a fresh start. Tell me what you need and I'll do my best.",
               "Thanks for the patience! Go ahead and ask again, and I'll try to answer it properly."]),
    "tip": (["Want a quick tip?", "Shall I give you a tip to get started?"],
            ["Start small: ten minutes a day is better than one long session once a week.", "Begin with what you enjoy, then add a little more each day."]),
}
ACTIVITIES = [("writing a poem", ["What's the poem about?", "Nice! Do you already have a topic or a first line in mind?", "That sounds fun. Is it for yourself or to share?"]),
              ("learning the guitar", ["Cool! Which song would you like to play first?", "Nice choice. Are you teaching yourself or taking lessons?"]),
              ("baking bread", ["Yum! What kind of bread are you thinking of?", "Nice. Have you baked before, or is this your first loaf?"]),
              ("planning a trip", ["Exciting! Where are you thinking of going?", "Fun! Do you have a place in mind yet?"]),
              ("starting a garden", ["Lovely! What would you like to grow?", "Nice. Do you have a sunny spot picked out?"]),
              ("reading more", ["Good plan! What kind of books do you like?", "Nice! Are you reading anything right now?"]),
              ("painting something", ["Cool! What are you painting?", "Nice. Do you paint with watercolors, acrylics, or something else?"]),
              ("making a short film", ["Awesome! What's the story about?", "Cool project. Who's in it?"]),
              ("learning to cook", ["Great idea! What would you like to cook first?", "Nice. Do you have a favorite dish you want to learn?"])]
LEAD = ["im thinking about {x}", "uhm am thinking about {x}", "i was gonna try {x}", "been thinking about {x} lately", "so im {x} this weekend", "i might start {x}", "uh im {x} rn"]


def accept(rng, n):
    out = []
    for _ in range(n):
        k = rng.choice(list(OFFERS))
        offers, deliv = OFFERS[k]
        lead = rng.choice([("tell me something", "Sure! What would you like to talk about?"), ("hmm im not really sure", offers[0]), ("i dunno what to do", offers[0])])
        conv = [("user", lead[0]), ("assistant", rng.choice(offers) if rng.random() < .6 else lead[1] if lead[1] in offers else rng.choice(offers))]
        conv += [("user", rng.choice(ACCEPT)), ("assistant", rng.choice(deliv))]
        if rng.random() < .3:
            conv += [("user", rng.choice(["nice", "thanks", "cool thanks", "love it", "another one"])), ("assistant", "Glad you liked it! Want me to do another, or move on to something else?")]
        out.append(conv)
    return out


def activity(rng, n):
    out = []
    for _ in range(n):
        x, replies = rng.choice(ACTIVITIES)
        out.append([("user", rng.choice(LEAD).format(x=x)), ("assistant", rng.choice(replies))])
    return out


TEASE_HI = ["hi", "hey", "yo", "sup", "hello", "heya", "hiya"]
TEASE_NICK = ["ya dingus", "dude", "mate", "buddy", "my guy", "ya goof", "champ", "nerd", "legend", "ya muppet", "pal", "ya clown", "dork"]
TEASE_A = ["Hey! I'm doing well, thanks for asking. How are you?", "Hi there! Doing great, thanks. How about you?", "Hey hey! All good here. How's your day going?",
           "I'm good, thanks! How are you doing?", "Doing fine, thanks. What's up with you?", "Hello! I'm doing well. What have you been up to?"]


def teasing(rng, n):
    """Friendly insults / nicknames after a greeting get a plain friendly answer: no invented names, no 'nice to meet you'."""
    out = []
    for _ in range(n):
        q = f"{rng.choice(TEASE_HI)} how are you {rng.choice(TEASE_NICK)}" if rng.random() < .6 else f"{rng.choice(TEASE_HI)} {rng.choice(TEASE_NICK)}"
        a = rng.choice(TEASE_A) if "how are you" in q else rng.choice(["Hey! What's up?", "Hi! How's it going?", "Hello! What's on your mind?"])
        conv = [("user", q), ("assistant", a)]
        if rng.random() < .4:
            conv += [("user", rng.choice(["im good", "pretty good u", "not bad", "tired lol", "good thx"])), ("assistant", rng.choice(["Glad to hear it! What are you up to today?", "Nice! Anything fun planned?", "Hope it gets better! Want to chat about something?"]))]
        out.append(conv)
    return out


BORED_U = ["i'm bored. tell me something fun to do.", "im bored what can i do", "give me something fun to do", "i have nothing to do, any ideas?", "what should i do today",
           "tell me something fun to do", "any fun ideas for a rainy day?", "im bored, suggest something", "what is a fun thing to do at home", "got any ideas for the weekend?",
           "i need something to do", "help me find a hobby", "what can i do when im bored"]
BORED_A = ["Here are a few ideas: try a new recipe, take a walk and notice five new things, or write a short story about your day. Want more ideas?",
           "You could draw something from memory, call a friend you haven't talked to in a while, or learn a card trick. Which sounds fun?",
           "How about making a playlist of songs you love, tidying one small corner of your room, or going outside for fresh air? I can suggest more.",
           "Try a quick challenge: build something from whatever is on your desk, learn five words in a new language, or do a short workout. Pick one!",
           "Some ideas: bake something simple, read a chapter of a book, or play a board game. Do you prefer something calm or active?",
           "You could start a tiny project, like a paper airplane contest, a puzzle, or planting a seed in a cup. Want something indoors or outdoors?"]


def bored(rng, n):
    out = []
    for _ in range(n):
        conv = [("user", rng.choice(BORED_U)), ("assistant", rng.choice(BORED_A))]
        if rng.random() < .4:
            conv += [("user", rng.choice(["indoors", "something calm", "outside", "something active", "the first one", "the second one", "ok that sounds fun"])),
                     ("assistant", rng.choice(["Great choice! Start small, and tell me how it goes.", "Nice! Give it ten minutes and see if you enjoy it. Want a tip to get started?",
                                               "Sounds good! Take it step by step, and have fun with it."]))]
        out.append(conv)
    return out


GUESS_U = ["guess my favourite {k}!", "guess my favorite {k}", "can you guess my favorite {k}?", "bet you cant guess my favourite {k}", "guess what my favorite {k} is"]
GUESS = {"dessert": ["ice cream", "chocolate cake", "apple pie", "cheesecake", "pudding", "brownies"], "color": ["blue", "green", "red", "purple", "yellow"],
         "animal": ["dog", "cat", "dolphin", "panda", "owl"], "season": ["summer", "autumn", "spring", "winter"], "fruit": ["mango", "strawberry", "apple", "banana"],
         "drink": ["hot chocolate", "orange juice", "iced tea", "coffee"], "food": ["pizza", "pasta", "sushi", "tacos", "fried rice"]}
GUESS_A = ["Hmm, let me guess: {g}? Am I close?", "I'll say {g}! Did I get it?", "My guess is {g}. How did I do?", "Ooh, tough one. Maybe {g}? Tell me if I'm right!"]
GUESS_R = ["Ha, {x} is a great choice! What do you like about it?", "Nice, {x}! I wasn't close, but that sounds good. Do you have it often?",
           "{x}? Good pick! When did you first try it?", "Ah, {x}! Thanks for telling me. Is there a favorite place you get it?"]
GUESS_YES = ["Yes!", "yep you got it", "wow how did you know", "haha yes"]
GUESS_NO = ["nope", "not quite", "no its {x}", "close but no, its {x}"]
FOODS = [("chicken rice", ["the chili sauce", "the soft rice", "the crispy skin"]), ("laksa", ["the spicy broth", "the thick noodles"]), ("pizza", ["the crust", "the extra cheese"]),
         ("ramen", ["the rich broth", "the soft egg"]), ("tacos", ["the fresh salsa", "the crunchy shell"]), ("pancakes", ["the maple syrup", "the fluffy middle"]),
         ("dumplings", ["the dipping sauce", "the juicy filling"]), ("curry", ["the spices", "the creamy sauce"])]
FOOD_Q = ["whats ur fav food", "do you have a favorite food?", "what do you like to eat"]
FOOD_FOLLOW = ["{d} is a good one! What do you like most about it?", "Ooh, {d}! Do you make it yourself or get it from somewhere?", "Nice taste! How often do you have {d}?"]
DETAIL_R = ["{x} makes a big difference, doesn't it? Do you like it spicy, sweet, or something in between?", "I can see why you like {x}. Is there a version of {d} you'd never skip?",
            "{x} sounds like the best part. Have you ever tried making {d} at home?", "Good call on {x}! Would you eat {d} for lunch or dinner?"]


def guess(rng, n):
    out = []
    for _ in range(n):
        k = rng.choice(list(GUESS)); g = rng.choice(GUESS[k]); x = rng.choice([v for v in GUESS[k] if v != g])
        conv = [("user", rng.choice(GUESS_U).format(k=k)), ("assistant", rng.choice(GUESS_A).format(g=g))]
        if rng.random() < .8:
            if rng.random() < .3:
                conv += [("user", rng.choice(GUESS_YES)), ("assistant", rng.choice(["Yay, lucky guess! What do you love about it?", "I'm glad I got it! Do you have it often?"]))]
            else:
                conv += [("user", rng.choice(GUESS_NO).format(x=x)), ("assistant", rng.choice(GUESS_R).format(x=x))]
        out.append(conv)
    return out


def food_chat(rng, n):
    """The follow-up question changes every turn and picks up the detail the user just gave (no repeated 'any other favorite recipes?')."""
    out = []
    for _ in range(n):
        d, details = rng.choice(FOODS); x = rng.choice(details)
        conv = [("user", rng.choice(["uh ", "", "yea ", "hmm "]) + d), ("assistant", rng.choice(FOOD_FOLLOW).format(d=d)),
                ("user", rng.choice(["its ", "mostly ", "i love ", "probably "]) + x), ("assistant", rng.choice(DETAIL_R).format(x=x, d=d))]
        if rng.random() < .5:
            conv += [("user", rng.choice(["yea lunch", "dinner mostly", "i make it myself", "spicy", "sweet", "both"])), ("assistant", rng.choice(["Sounds delicious! Maybe I should ask: what would you pair it with?", "Good combo! Do you have a go-to drink with it?", "Love that. What's the best one you've ever had?"]))]
        out.append(conv)
    return out


def build(seed: int = 0):
    rng = random.Random(seed)
    return guess(rng, 700) + food_chat(rng, 600) + bored(rng, 900) + accept(rng, 2200) + activity(rng, 900) + teasing(rng, 700)
