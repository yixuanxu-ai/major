---
license: agpl-3.0
language: en
pipeline_tag: text-generation
tags: [chat, tiny, esp32, microcontroller, 2-bit]
---

<p align="center"><img src="banner.png" alt="Major 1" width="100%"></p>

<div align="center" style="display: flex; justify-content: center; gap: 12px; margin-bottom: 32px;">
  <a href="https://yixuanxu-ai.github.io/major/chat/"><img src="button-try.png" alt="Try out" width="150" style="margin: 0;"></a>
  <a href="https://github.com/yixuanxu-ai/major"><img src="button-github.png" alt="GitHub" width="150" style="margin: 0;"></a>
</div>

# Major 1 Flash

A chat model small enough for a microcontroller. It answers straight away, knows some everyday facts, and uses a small calculator for sums. [Major 1 Think](https://huggingface.co/theguywhosucks/major-1-think) is the same size and writes a short plan before every reply.

**9 December 2026: Major 1 is now Major 1 Flash**, with new weights. The first Major 1 is in this repository's [history](https://huggingface.co/theguywhosucks/major-1-flash/commits/main).

For a sum it writes the working, the program running it fills in the result, and it says the answer:

```
Thinking: 763 + 918 = 1681
Answer: 763 plus 918 is 1681.
```

| | |
|---|---|
| Parameters | 43.36M |
| Weights | 2-bit (4-bit embedding), 13.2 MB |
| Memory | 512 tokens |
| Language | English |
| Architecture | Needle 2 (Hadamard MLP, engram tables, 4-lane residual stream), trained from scratch |
| Target | ESP32-S3 with 16 MB flash and 8 MB PSRAM; also runs on any CPU |

## Files

| File | Size | What it is |
|---|---|---|
| `major-1-flash.cact` | 13.2 MB | the real model: 2-bit weights and the tokenizer in one file |
| `major-1-flash.gguf` | 86.9 MB | the same weights unpacked to FP16, for conversion and research |
| `chat.py`, `major/`, `tokenizer.model` | | run it in Python |

**The GGUF does not run in Ollama, LM Studio or llama.cpp.** None of them supports this architecture yet, and they stop with `unknown model architecture: 'needle2'`. Use the `.cact` file.

## Run it

**C (fast, the same engine as the chip).** You need git, CMake and a C compiler. Tested on Linux.

```bash
pip install huggingface_hub
hf download theguywhosucks/major-1-flash major-1-flash.cact --local-dir .
git clone https://github.com/yixuanxu-ai/major
cd major
cmake -S host -B build/host -DCMAKE_BUILD_TYPE=Release && cmake --build build/host -j
./build/host/nd_chat ../major-1-flash.cact --temp 0.3 --calc 1
```

**Keep `--calc 1`.** It turns on the calculator this model was trained with. If you cloned the code before 9 December, run `git pull` and build again.

**Python (simple, but slow).** It recalculates the whole chat for every word, so a reply can take from a few seconds to a minute, depending on your computer.

```bash
pip install torch numpy sentencepiece huggingface_hub
hf download theguywhosucks/major-1-flash --local-dir major-1-flash --exclude "*.gguf"
cd major-1-flash
python chat.py
```

Or from your own code, inside that folder:

```python
from chat import Chat
c = Chat()
print(c.say("hi there"))
```

**If you write your own loop, add the calculator.** When the model has just written `<number> <sign> <number> =`, append the result yourself and let it continue. `next_id()` in `major/sample.py` does this.

To put it on a board, see the [repository](https://github.com/yixuanxu-ai/major).

**No install:** [chat on the website](https://yixuanxu-ai.github.io/major/).

## Results

| Test | First Major 1 | **Major 1 Flash** |
|---|---|---|
| One-step maths, worded in new ways (155) | 14 | **142** |
| Problems with several steps (40) | not run | 14 |
| Facts it was taught, asked in new ways (225) | 10% | **78%** |
| Facts it was never taught (45) | not run | 3 |
| Short follow-ups, such as "What about Germany?" (39) | 7 | **32** |
| Conversation checks (160) | 32% | **51%** |
| Remembers a fact after 1 to 9 other questions (60) | 52 | 54 |
| Says its own name, asked in different ways (30) | 21 | **27** |

The maths scores for Flash are with the calculator on. Flash is an equal blend of two training runs, chosen because it did best on some of these tests, so its scores may be slightly flattering. The public benchmarks (ARC, PIQA, HellaSwag) were not repeated for Flash; the first Major 1 averaged 35.9, close to guessing.

The tests are our own and small, so differences of a few points are noise. Every number and its caveats are in the [white paper](https://yixuanxu-ai.github.io/major/paper/).

## Limits

- Often misses the point of a message and gives a stock reply.
- It knows the facts it was taught and very little else, and it makes up the rest.
- Maths works for one step at a time. Problems with several steps mostly fail.
- If you never told it your name, it sometimes makes one up.
- It gets worse in chats longer than its 512-token memory.
- Not for code.
- **It does not understand serious or distressing messages. Do not use it for support, safety or medical questions.**

## Training data

FineWeb-Edu, Cosmopedia, TinyStories, Simple English Wikipedia, smol-smoltalk, everyday-conversations, OASST1, Dolly 15k, conversations written by Qwen2.5-7B-Instruct, and generated sets. Some of these are share-alike (CC BY-SA). The architecture, file format and tokenizer come from Needle 2 by Cactus Compute (Apache-2.0); no Needle weights are used.

## License

AGPL-3.0 (`LICENSE`). The Needle 2 parts keep their Apache-2.0 license (`LICENSE.needle2`).
