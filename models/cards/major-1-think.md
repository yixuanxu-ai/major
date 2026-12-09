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

# Major 1 Think

[Major 1](https://huggingface.co/theguywhosucks/major-1-flash) (now Major 1 Flash), tuned to write a short plan before every reply. It is the same size, it stays on topic more often, and it can do a bit of maths.

**Updated 8 December 2026:** more facts, short follow-up questions, and a calculator for sums. The first release is in this repository's [history](https://huggingface.co/theguywhosucks/major-1-think/commits/main).

```
Thinking:
- asks: they ask about my name
- remember: my name is orla
- key: Your name is Orla.
Answer: Your name is Orla.
```

For maths it writes the sum, the program running it fills in the result, and it says the answer:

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
| `major-1-think.cact` | 13.2 MB | the real model: 2-bit weights and the tokenizer in one file |
| `major-1-think.gguf` | 86.9 MB | the same weights unpacked to FP16, for conversion and research |
| `chat.py`, `major/`, `tokenizer.model` | | run it in Python |

**The GGUF does not run in Ollama, LM Studio or llama.cpp.** None of them supports this architecture yet, and they stop with `unknown model architecture: 'needle2'`. Use the `.cact` file.

## Run it

**C (fast, the same engine as the chip).** You need git, CMake and a C compiler. Tested on Linux.

```bash
pip install huggingface_hub
hf download theguywhosucks/major-1-think major-1-think.cact --local-dir .
git clone https://github.com/yixuanxu-ai/major
cd major
cmake -S host -B build/host -DCMAKE_BUILD_TYPE=Release && cmake --build build/host -j
./build/host/nd_chat ../major-1-think.cact --temp 0.3 --calc 1
```

**Keep `--calc 1`.** It turns on the calculator this model was trained with. Without it, the model guesses the results. If you cloned the code before 8 December, run `git pull` and build again.

**Python (simple, but slow).** It recalculates the whole chat for every word, so a reply can take from a few seconds to a minute, depending on your computer.

```bash
pip install torch numpy sentencepiece huggingface_hub
hf download theguywhosucks/major-1-think --local-dir major-1-think --exclude "*.gguf"
cd major-1-think
python chat.py
```

Or from your own code, inside that folder:

```python
from chat import Chat
c = Chat()
print(c.say("hi there"))
```

**If you write your own loop, add the calculator.** When the model has just written `<number> <sign> <number> =`, append the result yourself and let it continue. `calc()` and `next_id()` in `major/sample.py` do this.

**Also remove old plans from the history.** Give the model only the text after `Answer:` from its earlier replies, as it was trained. With the plans left in, they fill the 512-token memory and it forgets. `chat.py` does this for you; the C program above does not, so use `/reset` there when a chat gets long.

**No install:** [chat on the website](https://yixuanxu-ai.github.io/major/) with a free account.

## Results

| Test | First Major 1 | Think, first release | **Think, now** |
|---|---|---|---|
| One-step maths, worded in new ways (155) | 14 | 18 | **130** |
| Facts it was taught, asked in new ways (225) | 10% | 12% | **80%** |
| Short follow-ups, such as "What about Germany?" (39) | 7 | 0 | **27** |
| Remembers a fact after 1 to 9 other questions (60) | 52 | 56 | 58 |
| Conversation checks (160) | 32% | **51%** | 47% |
| Problems with several steps (40) | not run | not run | 2 |
| Facts it was never taught (45) | not run | not run | 3 |

The maths scores for the new version are with the calculator on. On public benchmarks (ARC, PIQA, HellaSwag) it averages 36.1, against 35.9 for Major 1 and 39.0 for GPT-2: close to guessing.

The tests are our own and small, so differences of a few points are noise. Every number and its caveats are in the [white paper](https://yixuanxu-ai.github.io/major/paper/).

## Limits

- The plan is routing, not reasoning: it says what was asked and what to copy, and a wrong plan gives a wrong answer.
- Each plan adds about 38 tokens, so replies are slower.
- Unreadable input can make it repeat letters inside the plan. Stop it if the same text repeats.
- It knows the facts it was taught and very little else, and it makes up the rest.
- Maths works for one step at a time. Problems with several steps mostly fail, and it misreads prices with cents. Asking "are you sure?" after a sum can set off a wrong one.
- Not for code.
- **It does not understand serious or distressing messages. Do not use it for support, safety or medical questions.**

## Training data

FineWeb-Edu, Cosmopedia, TinyStories, Simple English Wikipedia, smol-smoltalk, everyday-conversations, OASST1, Dolly 15k, conversations written by Qwen2.5-7B-Instruct, and generated sets. Some of these are share-alike (CC BY-SA). The architecture, file format and tokenizer come from Needle 2 by Cactus Compute (Apache-2.0); no Needle weights are used.

## License

AGPL-3.0 (`LICENSE`). The Needle 2 parts keep their Apache-2.0 license (`LICENSE.needle2`).
