"""Sentence-completion ("cloze") conversations for `major`.

The user types the start of a statement (often lower-case, sometimes after a
one-line setup) and the assistant finishes it in a full sentence. Teaches the
model to continue the user's own text instead of treating every message as a
fresh question.

Held out ON PURPOSE: any fact whose answer is also asked by the 100 fixed eval
prompts (France/Paris, sky colour, days in a week, spiders, moo, boiling point,
biggest ocean/animal/mountain, bees, penguins, snow, Shakespeare, the moon, the
UK/London...). Training on them would inflate the eval score.
"""
from __future__ import annotations

import random

CAPITALS = [("Italy", "Europe", "Rome"), ("Spain", "Europe", "Madrid"), ("Germany", "Europe", "Berlin"),
            ("Portugal", "Europe", "Lisbon"), ("Greece", "Europe", "Athens"), ("Ireland", "Europe", "Dublin"),
            ("Norway", "Europe", "Oslo"), ("Sweden", "Europe", "Stockholm"), ("Poland", "Europe", "Warsaw"),
            ("Austria", "Europe", "Vienna"), ("Finland", "Europe", "Helsinki"), ("Denmark", "Europe", "Copenhagen"),
            ("Belgium", "Europe", "Brussels"), ("the Netherlands", "Europe", "Amsterdam"),
            ("Japan", "Asia", "Tokyo"), ("China", "Asia", "Beijing"), ("India", "Asia", "New Delhi"),
            ("Thailand", "Asia", "Bangkok"), ("South Korea", "Asia", "Seoul"), ("Turkey", "Asia", "Ankara"),
            ("Egypt", "Africa", "Cairo"), ("Kenya", "Africa", "Nairobi"), ("Morocco", "Africa", "Rabat"),
            ("Canada", "North America", "Ottawa"), ("Mexico", "North America", "Mexico City"),
            ("Cuba", "North America", "Havana"), ("Brazil", "South America", "Brasilia"),
            ("Argentina", "South America", "Buenos Aires"), ("Peru", "South America", "Lima"),
            ("Chile", "South America", "Santiago"), ("Australia", "Oceania", "Canberra")]

# (fragment, completion sentence)
FACTS = [
    ("Grass is usually", "Grass is usually green."), ("A banana is", "A banana is yellow when it is ripe."),
    ("A baby dog is called a", "A baby dog is called a puppy."), ("A baby cat is called a", "A baby cat is called a kitten."),
    ("A baby sheep is called a", "A baby sheep is called a lamb."), ("A dog says", "A dog says woof."),
    ("A cat says", "A cat says meow."), ("A duck says", "A duck says quack."),
    ("The planet closest to the sun is", "The planet closest to the sun is Mercury."),
    ("The largest planet in our solar system is", "The largest planet in our solar system is Jupiter."),
    ("The red planet is", "The red planet is Mars."), ("The Earth goes around the", "The Earth goes around the Sun."),
    ("The opposite of big is", "The opposite of big is small."), ("The opposite of up is", "The opposite of up is down."),
    ("The opposite of day is", "The opposite of day is night."), ("The opposite of happy is", "The opposite of happy is sad."),
    ("A triangle has", "A triangle has three sides."), ("A square has", "A square has four equal sides."),
    ("There are twelve months in a", "There are twelve months in a year."), ("There are 24 hours in a", "There are 24 hours in a day."),
    ("Water freezes into", "Water freezes into ice."), ("Ice cream is usually", "Ice cream is usually cold and sweet."),
    ("You brush your teeth with a", "You brush your teeth with a toothbrush."), ("You eat soup with a", "You eat soup with a spoon."),
    ("You wear shoes on your", "You wear shoes on your feet."), ("You can see the stars at", "You can see the stars at night."),
    ("A fish lives in", "A fish lives in water."), ("Birds build nests to", "Birds build nests to lay their eggs and raise their chicks."),
    ("A doctor works in a", "A doctor usually works in a hospital or a clinic."), ("A teacher works in a", "A teacher usually works in a school."),
    ("Bread is made from", "Bread is made from flour, water and yeast."), ("Butter is made from", "Butter is made from cream or milk."),
    ("The first month of the year is", "The first month of the year is January."), ("The last month of the year is", "The last month of the year is December."),
    ("After winter comes", "After winter comes spring."), ("After Monday comes", "After Monday comes Tuesday."),
    ("Humans have two", "Humans have two eyes, two ears and two hands."), ("A bicycle has two", "A bicycle has two wheels."),
    ("A car has four", "A car has four wheels."), ("Rain falls from", "Rain falls from clouds."),
    ("A rose is a type of", "A rose is a type of flower."), ("An oak is a type of", "An oak is a type of tree."),
    ("Honey is", "Honey is sweet and sticky."), ("Lemons taste", "Lemons taste sour."),
]
LEAD = ["", "", "", "", "finish the sentence: ", "complete this: ", "continue: ", "complete the sentence: "]


def _lower(s, rng):
    return s.lower() if rng.random() < 0.5 else s


def build(seed: int = 0, per_item: int = 4):
    rng = random.Random(seed)
    out = []
    for country, cont, city in CAPITALS:
        cname = country[0].upper() + country[1:]
        for _ in range(per_item):
            kind = rng.randrange(4)
            if kind == 0:
                q = f"{cname} is a country in {cont}. Its capital is"
                a = f"{cname} is a country in {cont}, and its capital is {city}."
            elif kind == 1:
                q = f"The capital of {country} is"
                a = f"The capital of {country} is {city}."
            elif kind == 2:
                q = f"{city} is the capital of"
                a = f"{city} is the capital of {country}."
            else:
                q = f"{cname} is in {cont}. The capital city of {country} is"
                a = f"The capital city of {country} is {city}."
            lead = rng.choice(LEAD)
            q = _lower(lead + q, rng) + rng.choice(["", "", "...", " ..."])
            out.append([("user", q), ("assistant", a)])
    for frag, full in FACTS:
        for _ in range(per_item):
            lead = rng.choice(LEAD)
            q = _lower(lead + frag, rng) + rng.choice(["", "", "...", " ..."])
            out.append([("user", q), ("assistant", full)])
    return out
