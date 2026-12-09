---
title: Introducing Major 1 Flash
date: 9 December 2026
image: flash
summary: The new Major 1. It answers straight away, knows more facts and uses a calculator for sums.
---

Major 1 Flash is the new version of Major 1, our tiny chat model. The whole thing is 13.2 MB, about the size of a few photos, and it answers straight away without writing a plan first.

It replaces the first Major 1 on the website today, and the weights are free to download.

## What's new

**It can do sums.** The first Major 1 guessed at maths and was nearly always wrong. Flash writes the sum, a small calculator fills in the result, and Flash says the answer.

```
You    Nora had 12 pens and lost 4. How many are left?
Flash  12 - 4 = 8
       Nora has 8 pens left.
```

**It keeps up with short questions.** You don't have to repeat yourself.

```
You    What is the capital of China?
Flash  The capital of China is Beijing.
You    What about Germany?
Flash  The capital of Germany is Berlin.
```

**It knows more everyday facts**, and it says its own name more reliably.

## How it did

| Test | First Major 1 | Major 1 Flash |
|---|---|---|
| One-step maths | 14 of 155 | **142 of 155** |
| Facts it was taught, asked in new ways | 10% | **78%** |
| Short follow-up questions | 7 of 39 | **32 of 39** |
| Conversation checks | 32% | **51%** |
| Remembering something you told it | 52 of 60 | 54 of 60 |
| Saying its own name | 21 of 30 | **27 of 30** |

These are our own small tests, so a gap of a few points means little. Flash is a blend of two training runs, picked partly because it did well on some of these tests, so its scores may be slightly flattering.

## What it still gets wrong

- **Problems with several steps.** It solved 14 of 40.
- **Facts it was never taught.** It got 3 of 45, and it makes things up instead of saying it doesn't know.
- **Long chats.** It remembers about 512 tokens, a few hundred words, and gets worse after that.
- **The point of your message.** It sometimes misses it and gives a stock reply.

It doesn't understand serious or distressing messages, so please don't use it for support, safety or medical questions.

## Try it

[Chat with Major 1 Flash](../../chat/) on the website, no account needed. You can also [download it from Hugging Face](https://huggingface.co/theguywhosucks/major-1-flash), or read the [white paper](../../paper/) for every number.
