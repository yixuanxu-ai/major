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

# Major 1

A chat model small enough for a microcontroller. Good at short, friendly conversation. For better conversations at the same size, see [Major 1 Think](https://huggingface.co/theguywhosucks/major-1-think).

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
| `major-1.cact` | 13.2 MB | the real model: 2-bit weights and the tokenizer in one file |
| `major-1.gguf` | 86.9 MB | the same weights unpacked to FP16, for conversion and research |
| `chat.py`, `major/`, `tokenizer.model` | | run it in Python |

**The GGUF does not run in Ollama, LM Studio or llama.cpp.** None of them supports this architecture yet, and they stop with `unknown model architecture: 'needle2'`. Use the `.cact` file.

## Run it

**C (fast, the same engine as the chip).** You need git, CMake and a C compiler. Tested on Linux.

```bash
pip install huggingface_hub
hf download theguywhosucks/major-1 major-1.cact --local-dir .
git clone https://github.com/yixuanxu-ai/major
cd major
cmake -S host -B build/host -DCMAKE_BUILD_TYPE=Release && cmake --build build/host -j
./build/host/nd_chat ../major-1.cact --temp 0.3
```

**Python (simple, but slow).** It recalculates the whole chat for every word, so a reply can take from a few seconds to a minute, depending on your computer.

```bash
pip install torch numpy sentencepiece huggingface_hub
hf download theguywhosucks/major-1 --local-dir major-1 --exclude "*.gguf"
cd major-1
python chat.py
```

Or from your own code, inside that folder:

```python
from chat import Chat
c = Chat()
print(c.say("hi there"))
```

To flash it to a board, see the [repository](https://github.com/yixuanxu-ai/major).

**No install:** [chat on the website](https://yixuanxu-ai.github.io/major/).

## Results

| Test | Major 1 |
|---|---|
| Remembers a fact after 1 to 9 other questions (60) | 52 |
| Stays on topic (123 checks) | 32 |
| Arithmetic (130) | 44 |
| Facts never trained (31) | 4 |
| ARC-Easy / ARC-Challenge / PIQA / HellaSwag, zero-shot | 36.2 / 23.0 / 57.2 / 28.8 |

The benchmark row was measured on the checkpoint just before the released one.

The tests are our own and small, so differences of a few points are noise. Every number and its caveats are in the [white paper](https://yixuanxu-ai.github.io/major/paper/).

## Limits

- Often misses the point of a message and gives a stock reply.
- Facts are unreliable: a 13 MB model trained on 1.6B tokens knows very little.
- Not for code, and not reliable for maths beyond small sums.
- **It does not understand serious or distressing messages. Do not use it for support, safety or medical questions.**

## Training data

FineWeb-Edu, Cosmopedia, TinyStories, Simple English Wikipedia, smol-smoltalk, everyday-conversations, OASST1, Dolly 15k, conversations written by Qwen2.5-7B-Instruct, and generated sets. Some of these are share-alike (CC BY-SA). The architecture, file format and tokenizer come from Needle 2 by Cactus Compute (Apache-2.0); no Needle weights are used.

## License

AGPL-3.0 (`LICENSE`). The Needle 2 parts keep their Apache-2.0 license (`LICENSE.needle2`).
