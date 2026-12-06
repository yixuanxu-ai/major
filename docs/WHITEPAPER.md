# Major 1: a 43-million-parameter chat model that fits in a microcontroller's flash

*Technical report. Every number below is taken from `EXPERIMENTS.md`, `NOTES.md` or the files in `evals/`. Where a result is not available yet, this report says so.*

## Abstract

Major 1 is an English chat model with 43.36M parameters and 2-bit weights. Its 13.19 MB file fits in the 16 MB flash of an ESP32-S3, and its working memory of about 4 MB fits in the chip's 8 MB of PSRAM. We use the Needle 2 architecture exactly, train it from random initialisation on a budget of about US$20, and test the deployed numerics rather than the full-precision weights. The best model we have graded, major-v2, was trained on 1.45B tokens (Needle 2's reported corpus is about 153B) and gives on-topic, grammatical replies to 53 of 100 fixed prompts. Our own acceptance gate was 70. The model is good at short friendly conversation and weak at facts. This report describes the design, the training recipe, the evaluation method, what failed, and what we do not know.

## 1. Goal and constraints

- **Target hardware:** ESP32-S3 with 16 MB flash and 8 MB PSRAM. The model partition is 13.76 MB, the KV cache and activations must fit in PSRAM, and the context window is 256 tokens.
- **Scope:** English chat and simple question answering. No code, no other languages, no heavy reasoning.
- **Budget:** a hard dollar limit on rented GPUs, raised twice by the owner (US$15, then 20). Spend is read from the cloud provider's billing report, not from our own estimates.
- **Honest evaluation:** the test prompts must not have been seen in training, at the level of the question and, as we found, of the topic.

## 2. Architecture

The architecture is Needle 2 (Cactus Compute, Apache-2.0), reimplemented in PyTorch and checked against the released weights before any training: the released model loaded into our code matches an independent NumPy reference to 4.9e-7 relative error and the C engine to 1.7e-4, with the same argmax at every position.

- 27 layers, d_model 512, 8 query heads and 4 KV heads (grouped-query attention), head dimension 64, rotary positions, sliding window 256.
- Vocabulary of 8,192 (SentencePiece BPE), tied input and output embedding.
- A sigmoid output gate on attention, sandwich normalisation, and a **4-lane manifold-constrained residual stream** whose mixing matrices are made doubly stochastic by 20 Sinkhorn iterations.
- A **Hadamard MLP**: `d3 ⊙ H·silu(d2 ⊙ H·(d1 ⊙ x))`, with H a fixed orthonormal Walsh–Hadamard transform and d1, d2, d3 learned diagonals. This replaces the dense up and down projections.
- **Engram** blocks at layers 2 and 15: hashed 2-gram and 3-gram lookup tables injected through a learned gate.
- **Quantisation (CQ):** Hadamard-rotated groups, unit-normalised, coded against a Lloyd–Max codebook. Weights use 2 bits, the embedding 4 bits; norms, diagonals and gates stay in FP16. The KV cache is int8.

The released Needle 2 has 44.9M parameters because it carries two extra heads for tool retrieval. Major drops them, leaving **43.36M**.

## 3. Training

**Quantisation-aware training from step 0.** Weights are fake-quantised with a straight-through estimator throughout pretraining and SFT, and the int8 KV cache is simulated. Activations are not quantised, because the ESP32 engine computes them in float. Evaluation always uses the deployed numerics, because for a model trained this way the full-precision score is the worse one (3.45 against 3.38 at 5M parameters).

**Optimiser.** AdamW (β = 0.9, 0.95), weight decay 0.1 on matrices only, gradient clipping 1.0, BF16 autocast with FP32 master weights and FP32 residual lanes. Peak learning rate 2e-3 at 45M parameters, batch of about 131k tokens, sequence length 512 with the 256-token window mask.

**Schedule.** Warmup–stable–decay, so a finished run can be continued with a larger budget without re-warming. The run was continued twice (see below).

**Data (English only, streamed).** FineWeb-Edu, four Cosmopedia subsets, TinyStories and Simple English Wikipedia for pretraining. For chat: a conversational subset of smol-smoltalk, everyday-conversations, OASST1 and Dolly. Filters remove non-English text, code and maths-heavy text, exact duplicates, and anything that does not fit 256 tokens. The mixture shifts toward chat and Q&A during the final decay.

**Throughput.** The first benchmark ran at 43k tokens/s, limited by kernel-launch overhead. After removing graph breaks from the compiled model, passing the QAT mix as a tensor, and using a large batch, training reached **155–160k tokens/s on one H100, about US$7.4 per billion tokens**.

**Stages.**

| Stage | Tokens | Result |
|---|---|---|
| Pretrain (1) | 1.1B | validation 2.189 (Q2) |
| Chat SFT (v1) | 12M | 48/100 |
| Pretrain (2), resumed from the stable phase | to 1.45B | validation 2.1605 |
| Chat SFT (v2), with identity, follow-up and reasoning data | about 15M | 53/100 |
| Pretrain (3), low learning rate, resumed | to 1.63B | validation 2.1335 |
| Chat SFT (v3), with targeted fixes | 16M | 27/100 on the fresh set, below v2 (section 5) |

## 4. Synthetic data

Following the Needle method of data written by a larger model, we generated small-talk and follow-up conversations with Qwen2.5-7B-Instruct (Apache-2.0) on a single L4, at about US$0.2–0.3 per 8–22k prompts. Three lessons:

1. The teacher's JSON was often malformed. A strict parser kept 4,909 of 12,000 conversations (41%). A lenient fallback, applied to the saved raw outputs at no GPU cost, recovered about 10,000.
2. The teacher leaked a persona ("I love Manchester United") and answered bare greetings with invented topics. A persona-leak filter fixed this.
3. **Templates create attractors.** Our own name-introduction templates taught the model that a message starting "uh …" is someone giving their name, so "uh im good" got "Nice name, Isabel!". Data we write by hand has to be audited for the shortcuts it teaches.

## 5. Evaluation

**Method.** One hundred fixed prompts, run through the C engine at the deployed numerics at temperature 0.3, graded by reading every reply. A prompt passes only if the reply is on-topic, grammatical and sensible, and a false fact fails. The temperature was chosen by reading the same prompts at 0.7, 0.3 and greedy decoding.

**Results.**

| Model | Pass (of 100) |
|---|---|
| Pretrain only, 500M tokens | about 15 (rough read) |
| v1: 1.1B tokens + SFT | 48 |
| v2: 1.45B tokens + SFT with identity, follow-up and light reasoning data | 53 |

These are on the first prompt set, which is not topic-clean. On a **fresh 100-prompt set written before the v3 data, graded blind** (replies shuffled, strict), the scores were **v1 16, v2 31, v3 27**. v2 is clearly better than v1. v3, which has 180M more pretraining tokens and targeted fixes, is not better than v2: it improved multi-turn recall and identity and got worse on feelings and how-to answers, and it did not learn arithmetic (it writes the working in the right format with wrong sums). The difference between 31 and 27 is within the grading noise, so the honest reading is that v3 is no better. The likely cause is that the added template-generated data fires on unrelated inputs, but no ablation was run to confirm it.

| Category | v1 | v2 |
|---|---|---|
| Small talk (20) and feelings (10) | 21 | – |
| Simple facts (25) | 6 | 6 |
| Explanations (15) | 3 | 6 |
| Advice and how-to (15) | 11 | 12 |
| Opinion, creative, multi-turn (15) | 7 | 8 |

The gap between 48 and 53 is within our grading noise of about ±5. The clear signal is in the categories: identity, short explanations and advice improved; **simple facts did not**. A 43M-parameter model that has seen about 140 times fewer tokens than Needle 2 does not know many facts.

**Integrity, and what we got wrong.**

- **Contamination.** An audit of 127,958 training conversations found 8 of the first 100 prompts verbatim and 5 more reworded. They were replaced. Later synthetic data is filtered against every user turn of every eval prompt.
- **Topic overlap.** Our synthetic-data topic list overlapped with the subjects of the evaluation prompts ("why the sky is blue", "recycling", "houseplants"). The question was unseen, but the topic was not, so the v1 and v2 scores are not topic-clean. The v3 set of 100 fresh prompts was written before the new data, and teacher conversations that mention an eval topic are dropped by a keyword filter.
- **Reasoning.** With about 118k tokens of arithmetic, the model learned the *format* of working ("9 − 4 = …") but not reliable arithmetic. Confident wrong steps are worse than none, so the v3 data uses verified step-by-step sums.

## 6. Failure modes found by use

Chatting with the deployed model exposed failures the scored prompts did not: a wrong-mode attractor (greetings, name introductions, code) after short or slang input, wrong sentiment ("my cat walked on my keyboard" got "That's great!"), lost context across turns, and invented referents. We traced the greeting loop to the training data: 382 examples taught that "uh …", "im …" and "it's …" are name introductions, and none showed a user answering the assistant's question. The fix is data, not a larger model: answer-to-question and repair conversations, recall of earlier turns, matched-sentiment replies, keyboard-mash handling, short verified arithmetic and a small set of "I'm not sure" answers. **The result: it fixed some of these (recall, identity, mishap sentiment) and broke others, and v3 did not beat v2 overall.**

## 7. Deployment

- **Host engine.** The ESP32 engine builds for a normal CPU with a two-thread row-parallel matrix-vector kernel. Output is byte-identical to the single-thread engine, and it runs at about 30–55 tokens/s on the host.
- **Context restore.** A chat is rebuilt exactly by feeding past turns (`/feed`), verified identical over three fed turns, so reopening a chat continues it.
- **On the chip.** The firmware boots under Espressif's QEMU with 8 MB octal PSRAM and a 16 MB flash image: the model maps, PSRAM use is 4.05 MB, the chat task stack stays under 2.1 KB, and replies match the host engine. QEMU does not model timing. The device speed of about **530 ms per token** is an estimate from the reference Needle 2 port on the same shapes, not a measurement, so a 35-token reply should take about 20 seconds.
- **Parity.** The exported model matches the PyTorch deployed numerics to 2.5e-3 max relative logit error with int8 KV, with identical argmax and identical greedy replies in 10 of 10 prompts.

## 8. Cost

About US$20.6 had been spent by the end of the third stage (the third pretrain cost US$1.63 and its SFT US$0.24). The main run (1.1B tokens, 2 h 08 min on an H100) cost US$9.15, and each SFT cost about US$0.25–0.70. Two lessons: GPU benchmarks cost US$1.48, and the largest saving was removing graph breaks, which cut cost per token from 31 to 7.4 dollars per billion.

## 9. Limitations

- Facts are unreliable. This is the main limit, and it comes from the size of the pretraining corpus, not from the architecture.
- We did not reach our own 70/100 gate.
- The grades are by one reader and carry about ±5 of noise. The v1 and v2 numbers are not topic-clean.
- Only the very small SFT effects were compared, and no ablation says which added data helped.
- Device speed is estimated, not measured on hardware.
- The model has 256 tokens of context and no tools or internet access.

## 10. What we would do next

1. Ablate the SFT data additions one at a time, to find which ones hurt.
2. Pretrain on more tokens: knowledge scales with them, at about US$7.4 per billion, and the stable-phase checkpoint allows it.
3. Flash a real board and measure speed.
4. Run an ablation of the data additions, one at a time.

## Reproducing

The code, data builders, evaluation prompts, grades and this report are in the repository: `NOTES.md` (sources and choices), `EXPERIMENTS.md` (every run), `evals/` (prompts, grades, replies). A chat UI is in `web/`, and a terminal UI is `tools/major_tui.py`.
