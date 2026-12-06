"""Data for the King-1 Preview round (E15): jokes, topic statements, "huh?" repairs and a small set of hand-verified facts.

Why each exists (all were reported by the owner as transcripts):
  jokes    "i'd like a good joke" -> "Hello! How can I help you today?": the model fell back to its commonest opener because no training
           example showed what to do with a joke request. Fixed by teaching it a pool of short jokes (it memorises them; it does not invent).
  topics   "i was thinking about aerospace dynamics" -> "Hey, good to see you!": sharing a topic got a greeting. Fixed with engaged replies that ask
           about the topic and assert nothing about it.
  rephrase "huh?" / "what?" after a reply: ask the user to rephrase instead of drifting.
  facts    a small set of true facts (capitals, animals, planets, everyday numbers). The model has almost no knowledge; this teaches only these
           facts, and the evaluation reports separately (a) trained facts asked in unseen words and (b) facts that were never trained.

Held-out for the evaluation (never generated here): see tools/make_king_tests.py and evals/king_heldout.txt.
"""
from __future__ import annotations

import random

# ------------------------------------------------------------------------------ jokes
JOKES = [
    ("Why did the scarecrow win an award?", "Because he was outstanding in his field."),
    ("What do you call a fake noodle?", "An impasta."),
    ("Why don't eggs tell jokes?", "They'd crack each other up."),
    ("What do you call a bear with no teeth?", "A gummy bear."),
    ("Why did the bicycle fall over?", "It was two tired."),
    ("What do you call cheese that isn't yours?", "Nacho cheese."),
    ("Why did the math book look sad?", "It had too many problems."),
    ("What do you call a sleeping dinosaur?", "A dino-snore."),
    ("How does the moon cut his hair?", "Eclipse it."),
    ("Why did the cookie go to the doctor?", "It felt crummy."),
    ("What did the ocean say to the beach?", "Nothing, it just waved."),
    ("Why are ghosts bad liars?", "You can see right through them."),
    ("Why did the tomato turn red?", "It saw the salad dressing."),
    ("What is a computer's favorite snack?", "Microchips."),
    ("What do you call a dog that does magic?", "A labracadabrador."),
    ("Why did the teacher wear sunglasses?", "Her class was so bright."),
    ("What do cows do on a night out?", "They go to the moo-vies."),
    ("What kind of tree fits in your hand?", "A palm tree."),
    ("Why was the broom late?", "It over-swept."),
    ("What do you call a pig that does karate?", "A pork chop."),
    ("Why did the banana go to the doctor?", "It wasn't peeling well."),
    ("What has hands but can't clap?", "A clock."),
    ("Why don't skeletons fight each other?", "They don't have the guts."),
    ("What do you call a boomerang that doesn't come back?", "A stick."),
    ("Why did the student eat his homework?", "The teacher said it was a piece of cake."),
    ("What did one wall say to the other?", "I'll meet you at the corner."),
    ("What do you call a snowman in summer?", "A puddle."),
    ("Why was the belt arrested?", "For holding up a pair of pants."),
    ("What do you get when you cross a snowman and a dog?", "Frostbite."),
    ("Why do cows wear bells?", "Because their horns don't work."),
    ("Why did the picture go to jail?", "It was framed."),
    ("What do you call a bee that can't make up its mind?", "A maybe."),
    ("Why did the coffee file a police report?", "It got mugged."),
    ("What did the grape say when it got stepped on?", "Nothing, it just let out a little wine."),
    ("Why can't you trust an atom?", "They make up everything."),
    ("What's orange and sounds like a parrot?", "A carrot."),
    ("Why did the clock get kicked out of class?", "It tocked too much."),
    ("What do you call a lazy kangaroo?", "A pouch potato."),
    ("Why did the football coach go to the bank?", "To get his quarterback."),
    ("What do elves learn in school?", "The elf-abet."),
]
JOKE_ASK = [
    "tell me a joke", "got a joke for me?", "tell me something funny", "i want to hear a joke", "can you tell me a joke?", "joke please", "tell me a funny joke",
    "say a joke", "know any jokes?", "give me a joke", "tell me a short joke", "do you have a joke?", "i need a joke", "a joke please", "tell me another joke",
    "can you make a joke?", "tell me a silly joke", "how about a joke?", "crack a joke", "tell me a dad joke", "i want a funny one", "got any good jokes?",
    "lets hear a joke", "please tell me a joke", "tell me a kids joke",
]
JOKE_INTRO = ["Sure! ", "Okay, here's one: ", "Here you go: ", "Sure thing! ", "Alright: ", ""]
JOKE_AFTER_LAUGH = ["haha", "lol", "hahaha", "that was funny", "good one", "lmao", "ha that's good", "nice one"]
JOKE_AFTER_BAD = ["that was bad", "lol that was terrible", "so bad", "ok that was lame", "not funny", "meh"]
LAUGH_REPLY = ["Glad you liked it! Want another one?", "Ha, thanks! Want to hear another?", "Happy to make you smile. Another joke?", "Nice! I have more if you want one."]
BAD_REPLY = ["Ha, fair! Want to hear a different one?", "Okay, that one didn't land. Want to try another?", "Fair enough. I'll try a better one if you want."]
MORE = ["another one", "another", "one more", "tell me another", "again", "more please", "got another?"]


def _joke(rng, used):
    pool = [j for j in JOKES if j not in used] or JOKES
    j = rng.choice(pool); used.add(j)
    return j


def build_jokes(seed=0, n=1600):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        used = set()
        j = _joke(rng, used)
        conv = [("user", rng.choice(JOKE_ASK)), ("assistant", rng.choice(JOKE_INTRO) + j[0] + " " + j[1])]
        r = rng.random()
        if r < 0.35:
            conv += [("user", rng.choice(JOKE_AFTER_LAUGH)), ("assistant", rng.choice(LAUGH_REPLY))]
        elif r < 0.55:
            conv += [("user", rng.choice(JOKE_AFTER_BAD)), ("assistant", rng.choice(BAD_REPLY))]
        elif r < 0.85:
            j2 = _joke(rng, used)
            conv += [("user", rng.choice(MORE)), ("assistant", rng.choice(JOKE_INTRO) + j2[0] + " " + j2[1])]
        out.append(conv)
    return out


# ------------------------------------------------------------------------------ topic statements
TOPICS = [
    "football", "cooking", "space travel", "volcanoes", "chess", "gardening", "my exams", "a trip to Italy", "learning guitar", "ocean life", "the weather", "dinosaurs",
    "robots", "painting", "cycling", "jazz", "climate change", "coffee", "my new job", "moving house", "baking bread", "photography", "mountains", "birds", "trains",
    "video games", "poetry", "hiking", "ancient history", "learning languages", "fitness", "old movies", "the stars", "bridges", "electric cars", "tea", "board games",
    "fishing", "cats", "dogs", "rainforests", "airplanes", "music theory", "pottery", "running a marathon", "sailing", "clocks", "castles", "bees", "architecture",
    "tennis", "basketball", "camping", "knitting", "comic books", "magic tricks", "deserts", "islands", "submarines", "rockets", "the moon", "my garden", "road trips",
    "street food", "a school project", "writing a story", "drawing", "swimming", "skiing", "horses", "mushrooms", "maps", "telescopes", "puzzles", "origami",
    "my grandparents", "a birthday party", "wind turbines", "rivers", "lighthouses", "pirates", "dragons", "winter", "summer holidays", "bread", "chocolate", "pizza",
]
TOPIC_SAY = [
    "i was thinking about {t}", "im thinking about {t}", "i like {t}", "lately ive been into {t}", "ive been reading about {t}", "i want to talk about {t}",
    "lets talk about {t}", "{t} is interesting", "i was just thinking about {t}", "been thinking about {t} a lot", "i really like {t}", "im curious about {t}",
    "ive been into {t} lately", "thinking about {t} today", "i got into {t} recently",
]
TOPIC_REPLY = [
    "Oh, {t}! What got you thinking about it?", "Nice! What do you like most about {t}?", "That sounds fun. Is {t} something you do, or something you're curious about?",
    "{T} is a big topic. What part of it are you thinking about?", "Interesting! What made you start thinking about {t}?", "Cool. What would you like to say about {t}?",
    "I'm a small model, so I may get facts wrong, but I'm happy to chat about {t}. What's on your mind?", "Sounds good. Tell me more about {t}. What are you wondering?",
]
TOPIC_LIKE_ASK = ["do you like {t}?", "are you into {t}?", "whats your take on {t}?"]
TOPIC_LIKE_REPLY = ["I'm a small model, so I don't really have favorites, but {t} sounds fun. What do you like about it?",
                    "I don't have hobbies, but I'm happy to talk about {t}. What do you enjoy about it?"]
TOPIC_FOLLOW = {
    "just curious": ["That's a good reason to explore it. What would you like to know?", "Curiosity is a great start. What are you wondering about?"],
    "for school": ["Good luck with it! What part do you need help thinking through?", "That sounds like a good project. What are you working on first?"],
    "for fun": ["Fun is the best reason. What's the most enjoyable part for you?", "Nice, hobbies are great. What do you like to do most?"],
    "i dont know": ["That's okay. Sometimes a thought just shows up. What first made you think of it?", "No worries! We can just chat about it. What comes to mind?"],
    "no reason": ["Fair enough! Random thoughts are good ones. What comes to mind about it?", "That's okay. Want to just see where the chat goes?"],
    "a bit of everything": ["That sounds like a lot to enjoy. What do you like best?", "Nice variety. Which part is your favorite?"],
}


def _cap(s):
    return s[0].upper() + s[1:]


def build_topics(seed=0, n=3200):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        t = rng.choice(TOPICS)
        if rng.random() < 0.12:
            conv = [("user", rng.choice(TOPIC_LIKE_ASK).format(t=t)), ("assistant", rng.choice(TOPIC_LIKE_REPLY).format(t=t))]
        else:
            conv = [("user", rng.choice(TOPIC_SAY).format(t=t)), ("assistant", rng.choice(TOPIC_REPLY).format(t=t, T=_cap(t)))]
        if rng.random() < 0.4:
            k = rng.choice(list(TOPIC_FOLLOW))
            conv += [("user", k), ("assistant", rng.choice(TOPIC_FOLLOW[k]))]
        out.append(conv)
    return out


# ------------------------------------------------------------------------------ "huh?" repairs
HUH = ["huh?", "what?", "i dont get it", "what do you mean?", "that doesnt make sense", "wdym", "uh what", "huh", "sorry what?", "i dont understand", "what does that mean?", "??", "come again?"]
HUH_REPLY = ["Sorry, I wasn't clear. I'm a small model and I get mixed up sometimes. Could you ask me again in a different way?",
             "Sorry about that! I may have gotten it wrong. Could you say it another way?",
             "My mistake, that didn't make sense. Tell me what you'd like again and I'll try once more.",
             "Sorry, that came out confusing. What would you like to know?"]
HUH_BEFORE = [("tell me something interesting", "Honey never spoils, it can last for years."), ("how are you", "I'm good, thanks! What would you like to chat about?"),
              ("what should i eat", "How about a warm bowl of soup? It's easy and comforting."), ("any tips for sleeping", "Try keeping a regular bedtime and a dark, quiet room."),
              ("what is a rainbow", "A rainbow is a band of colors you can see in the sky after rain."), ("suggest a hobby", "Try drawing or gardening. Both are relaxing and easy to start."),
              ("how do i relax", "Take a few slow breaths and go for a short walk."), ("tell me a fun fact", "Octopuses have three hearts."),
              ("what do cats like", "Cats like naps, warm spots and playing with string."), ("give me advice", "Take things one small step at a time.")]


def build_rephrase(seed=0, n=900):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        u, a = rng.choice(HUH_BEFORE)
        conv = [("user", u), ("assistant", a), ("user", rng.choice(HUH)), ("assistant", rng.choice(HUH_REPLY))]
        if rng.random() < 0.3:
            conv += [("user", rng.choice(["ok", "never mind", "forget it", "nvm"])), ("assistant", rng.choice(["No problem! Ask me anything whenever you like.", "Okay! I'm here if you want to try again."]))]
        out.append(conv)
    return out


# ------------------------------------------------------------------------------ facts (hand-checked; short and true)
CAPITALS = [("France", "Paris"), ("Japan", "Tokyo"), ("Italy", "Rome"), ("Spain", "Madrid"), ("Germany", "Berlin"), ("Canada", "Ottawa"), ("Egypt", "Cairo"), ("Brazil", "Brasilia"),
            ("Australia", "Canberra"), ("India", "New Delhi"), ("China", "Beijing"), ("Kenya", "Nairobi"), ("Mexico", "Mexico City"), ("Portugal", "Lisbon"), ("Norway", "Oslo"),
            ("Greece", "Athens"), ("Argentina", "Buenos Aires"), ("Peru", "Lima"), ("Turkey", "Ankara"), ("Thailand", "Bangkok")]
CAP_Q = ["whats the capital of {c}", "what is the capital of {c}?", "capital of {c}?", "which city is the capital of {c}?", "tell me the capital of {c}"]
CAP_A = ["The capital of {c} is {a}.", "{a} is the capital of {c}.", "It's {a}."]
# (question variants, answer variants); every answer is a plain true statement
FACTS = [
    (["how many legs does a spider have", "spiders have how many legs?", "how many legs on a spider?"], ["A spider has eight legs.", "Eight."]),
    (["how many legs does an insect have", "how many legs do insects have?"], ["An insect has six legs.", "Six."]),
    (["how many legs does a dog have", "how many legs do dogs have?"], ["A dog has four legs.", "Four."]),
    (["how many days are in a week", "how many days in a week?", "days in a week?"], ["There are seven days in a week.", "Seven."]),
    (["how many months are in a year", "how many months in a year?", "months in a year?"], ["There are twelve months in a year.", "Twelve."]),
    (["how many days are in a year", "how many days in a year?"], ["There are 365 days in a year, and 366 in a leap year.", "365 in a normal year."]),
    (["how many hours are in a day", "how many hours in a day?"], ["There are 24 hours in a day.", "24."]),
    (["how many minutes are in an hour", "how many minutes in an hour?"], ["There are 60 minutes in an hour.", "60."]),
    (["how many seconds are in a minute", "how many seconds in a minute?"], ["There are 60 seconds in a minute.", "60."]),
    (["how many planets are in our solar system", "how many planets are there?", "how many planets orbit the sun?"], ["There are eight planets in our solar system.", "Eight."]),
    (["which planet is closest to the sun", "what is the closest planet to the sun?"], ["Mercury is the closest planet to the sun.", "Mercury."]),
    (["what is the largest planet", "which planet is the biggest?"], ["Jupiter is the largest planet.", "Jupiter."]),
    (["which planet do we live on", "what planet are we on?"], ["We live on planet Earth.", "Earth."]),
    (["what is at the center of our solar system", "what is the center of the solar system?"], ["The sun is at the center of our solar system.", "The sun."]),
    (["what orbits the earth", "what is the earths natural satellite?"], ["The moon orbits the Earth.", "The moon."]),
    (["which planet is called the red planet", "what is the red planet?"], ["Mars is called the red planet.", "Mars."]),
    (["at what temperature does water freeze", "when does water freeze?", "what is the freezing point of water?"], ["Water freezes at 0 degrees Celsius.", "0 degrees Celsius (32 Fahrenheit)."]),
    (["at what temperature does water boil", "when does water boil?", "what is the boiling point of water?"], ["Water boils at 100 degrees Celsius.", "100 degrees Celsius (212 Fahrenheit)."]),
    (["how many colors are in a rainbow", "how many colors does a rainbow have?"], ["A rainbow has seven colors.", "Seven."]),
    (["what color is the sky", "what color is the sky on a clear day?"], ["The sky looks blue on a clear day.", "Blue."]),
    (["what color is grass", "what color is fresh grass?"], ["Grass is green.", "Green."]),
    (["where does the sun rise", "in which direction does the sun rise?"], ["The sun rises in the east.", "In the east."]),
    (["where does the sun set", "in which direction does the sun set?"], ["The sun sets in the west.", "In the west."]),
    (["what is the largest ocean", "which ocean is the biggest?"], ["The Pacific Ocean is the largest ocean.", "The Pacific."]),
    (["what is the largest animal", "what is the biggest animal in the world?"], ["The blue whale is the largest animal.", "The blue whale."]),
    (["what is the fastest land animal", "which land animal is the fastest?"], ["The cheetah is the fastest land animal.", "The cheetah."]),
    (["what is the tallest animal", "which animal is the tallest?"], ["The giraffe is the tallest animal.", "The giraffe."]),
    (["what is a baby cat called", "what do you call a baby cat?"], ["A baby cat is called a kitten.", "A kitten."]),
    (["what is a baby dog called", "what do you call a baby dog?"], ["A baby dog is called a puppy.", "A puppy."]),
    (["what is a baby cow called", "what do you call a baby cow?"], ["A baby cow is called a calf.", "A calf."]),
    (["what does a tadpole turn into", "what do tadpoles become?"], ["A tadpole turns into a frog.", "A frog."]),
    (["what does a caterpillar turn into", "what do caterpillars become?"], ["A caterpillar turns into a butterfly or a moth.", "A butterfly."]),
    (["what do bees make", "what do bees produce?"], ["Bees make honey.", "Honey."]),
    (["what do cows give us", "what do we get from cows?"], ["Cows give us milk.", "Milk."]),
    (["what do plants need to grow", "what do plants need?"], ["Plants need sunlight, water and air to grow.", "Sunlight, water and air."]),
    (["what gas do we breathe in to live", "which gas do humans need to breathe?"], ["We breathe in oxygen.", "Oxygen."]),
    (["how many senses do humans have", "how many senses do we have?"], ["Humans have five main senses: sight, hearing, smell, taste and touch.", "Five."]),
    (["what does the heart do", "what is the job of the heart?"], ["The heart pumps blood around the body.", "It pumps blood."]),
    (["how many continents are there", "how many continents?"], ["There are seven continents.", "Seven."]),
    (["what is the coldest continent", "which continent is the coldest?"], ["Antarctica is the coldest continent.", "Antarctica."]),
    (["what is the tallest mountain on earth", "which mountain is the tallest?"], ["Mount Everest is the tallest mountain above sea level.", "Mount Everest."]),
    (["how many sides does a triangle have", "sides of a triangle?"], ["A triangle has three sides.", "Three."]),
    (["how many sides does a square have", "sides of a square?"], ["A square has four sides.", "Four."]),
    (["how many sides does a hexagon have", "sides of a hexagon?"], ["A hexagon has six sides.", "Six."]),
    (["what color do you get by mixing blue and yellow", "blue plus yellow makes what color?"], ["Mixing blue and yellow makes green.", "Green."]),
    (["what color do you get by mixing red and yellow", "red plus yellow makes what color?"], ["Mixing red and yellow makes orange.", "Orange."]),
    (["what do we call a person who flies a plane", "who flies a plane?"], ["A person who flies a plane is a pilot.", "A pilot."]),
    (["what do bees collect from flowers", "what do bees take from flowers?"], ["Bees collect nectar and pollen from flowers.", "Nectar and pollen."]),
    (["how many wheels does a car have", "wheels on a car?"], ["Most cars have four wheels.", "Four."]),
    (["what is frozen water called", "what do you call frozen water?"], ["Frozen water is called ice.", "Ice."]),
    (["what is the opposite of hot", "opposite of hot?"], ["The opposite of hot is cold.", "Cold."]),
    (["what is the opposite of up", "opposite of up?"], ["The opposite of up is down.", "Down."]),
]


def build_facts(seed=0, n=3600):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        if rng.random() < 0.35:
            c, a = rng.choice(CAPITALS)
            q, ans = rng.choice(CAP_Q).format(c=c), rng.choice(CAP_A).format(c=c, a=a)
        else:
            qs, ans_l = rng.choice(FACTS)
            q, ans = rng.choice(qs), rng.choice(ans_l)
        conv = [("user", q), ("assistant", ans)]
        if rng.random() < 0.18:                                         # a thank-you after a fact keeps chatting instead of greeting
            conv += [("user", rng.choice(["thanks", "thank you", "cool", "nice", "ok thanks"])), ("assistant", rng.choice(["You're welcome! Anything else?", "Happy to help!", "Anytime! What else would you like to know?"]))]
        out.append(conv)
    return out
