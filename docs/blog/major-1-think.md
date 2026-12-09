---
title: Introducing Major 1 Think
date: 8 December 2026
image: think
summary: The same tiny size, but it writes a short plan before every reply, and you can read it.
---

Major 1 Think is a chat model that writes a short plan before it replies. It is the same size as Major 1, 13.2 MB, and you can open the plan to see where an answer came from.

## Plan first, then answer

Before each reply, Think notes what you asked, anything from earlier in the chat that matters, and what it is going to say. Here it is after being told a name and then asked for a joke:

```
You    whats my name?

Think  asks: they ask about whats my name
       remember: my name is orla
       key: Your name is Orla.

       Your name is Orla.
```

The plan helps it find the right thing to say. It isn't deep reasoning, and a wrong plan gives a wrong answer.

## What's new

This version knows more facts, follows short questions like "What about Germany?", and has a calculator. For a sum, Think writes the working, the calculator fills in the result, and Think says the answer.

```
You    what is 763 plus 918
Think  763 + 918 = 1681
       763 plus 918 is 1681.
```

## How it did

| Test | Think, first release | Think, now |
|---|---|---|
| One-step maths | 18 of 155 | **130 of 155** |
| Facts it was taught, asked in new ways | 12% | **80%** |
| Short follow-up questions | 0 of 39 | **27 of 39** |
| Remembering something you told it | 56 of 60 | 58 of 60 |
| Conversation checks | **51%** | 47% |

Conversation slipped a little while the rest went up. These are our own small tests, so a gap of a few points means little.

On public benchmarks (ARC, PIQA and HellaSwag) it averages 36.1. The first Major 1 got 35.9 and GPT-2 got 39.0. All three are close to guessing.

## What it still gets wrong

- **Problems with several steps.** It solved 2 of 40, and it misreads prices with cents.
- **"Are you sure?"** Asking this after a sum can set off a wrong one.
- **Facts it was never taught.** It got 3 of 45, and it makes up the rest.
- **Speed.** Writing a plan makes every reply a bit slower.

It doesn't understand serious or distressing messages, so please don't use it for support, safety or medical questions.

## Try it

[Open the chat](../../chat/), sign in with a free account and pick Major 1 Think from the model menu. You can also [download it from Hugging Face](https://huggingface.co/theguywhosucks/major-1-think), or read the [white paper](../../paper/) for every number.
