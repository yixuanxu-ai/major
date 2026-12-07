# Major: a 43-million-parameter chat model that fits in a microcontroller's flash

*Technical report. Every number is taken from `docs/EXPERIMENTS.md`, `docs/NOTES.md` or the files in `evals/`. Where something was not measured, this report says so.*

## Abstract

Major is an English chat model with 43.36M parameters and 2-bit weights. Its 13.19 MB file fits in the 16 MB flash of an ESP32-S3, and its working memory fits the chip's 8 MB of PSRAM, tightly. We use the Needle 2 architecture exactly, train it from random initialisation on a budget of a few tens of US dollars, and always test the deployed numerics, not the full-precision weights. The model is good at short friendly conversation and weak at facts, arithmetic and anything that needs knowledge. On a blind, strict read of 100 fresh prompts it scores about 25 to 31 out of 100 (grading noise ±5). On standard zero-shot commonsense benchmarks it sits between GPT-2 and the smallest modern open models, far below models that saw hundreds of times more text (section 6). The public model, **Major 1**, was reached through four internal checkpoints; a server-only variant, **King-1 Preview**, adds a 1,024-token memory. This report describes what changed between them and what did not improve.

## 1. Goal and constraints

- **Target hardware:** ESP32-S3 with 16 MB flash and 8 MB PSRAM. The model partition is 13.76 MB; the KV cache and activations must fit in PSRAM.
- **Scope:** English chat and simple question answering. No code, no other languages, no heavy reasoning.
- **Budget:** a hard dollar limit on rented GPUs, raised by the owner several times. Spend is read from the cloud provider's billing report, not from our own estimates.
- **Honest evaluation:** test prompts must not have been seen in training, at the level of the question and (as we learned) of the topic.

## 2. Architecture

Needle 2 (Cactus Compute, Apache-2.0), reimplemented in PyTorch and checked against the released weights before any training: the released model loaded into our code matches an independent NumPy reference to 4.9e-7 relative error and the C engine to 1.7e-4, with the same argmax at every position.

- 27 layers, d_model 512, 8 query heads and 4 KV heads, head dimension 64, rotary positions. The attention window is a header field of the model file: 256 in the first checkpoints, **512 in the final model**.
- Vocabulary of 8,192 (SentencePiece BPE), tied embedding.
- A sigmoid output gate on attention, sandwich normalisation, and a **4-lane manifold-constrained residual stream** whose mixing matrices are made doubly stochastic by 20 Sinkhorn iterations.
- A **Hadamard MLP**: `d3 ⊙ H·silu(d2 ⊙ H·(d1 ⊙ x))`, with H a fixed Walsh–Hadamard transform and learned diagonals.
- **Engram** blocks at layers 2 and 15: hashed 2-gram and 3-gram lookup tables injected through a learned gate.
- **Quantisation (CQ):** Hadamard-rotated groups against a Lloyd–Max codebook. Weights use 2 bits, the embedding 4 bits; norms and gates stay in FP16. The KV cache is int8.

The released Needle 2 has 44.9M parameters because it carries two extra heads for tool retrieval. Major drops them, leaving **43.36M**.

## 3. Training

**Quantisation-aware training from step 0** with a straight-through estimator, and a simulated int8 KV cache. Evaluation always uses the deployed numerics, because for a model trained this way the full-precision score is the worse one (3.45 against 3.38 at 5M parameters).

**Optimiser.** AdamW (β = 0.9, 0.95), weight decay 0.1 on matrices only, clipping 1.0, BF16 autocast with FP32 master weights. Peak learning rate 2e-3, batch of about 131k tokens, sequence length 512.

**Data (English only, streamed).** FineWeb-Edu, four Cosmopedia subsets, TinyStories and Simple English Wikipedia for pretraining; a conversational subset of smol-smoltalk, everyday-conversations, OASST1 and Dolly for chat. Filters remove non-English text, code, maths-heavy text and duplicates.

**Throughput.** Removing graph breaks from the compiled model and using a large batch took training from 43k to **155–160k tokens/s on one H100, about US$7.4 per billion tokens**.

| Stage | Tokens | Result |
|---|---|---|
| Pretrain | 1.1B, then continued to 1.45B, then to 1.63B | validation 2.189, 2.1605, 2.1335 (Q2) |
| SFT, first checkpoint | 12M | 48/100 on the first prompt set |
| SFT, second (identity, follow-ups, light reasoning) | about 15M | 53/100 on the same set |
| SFT, third (targeted fixes) | 16M | no better than the second on fresh prompts |
| SFT, final: 512-token window, visible reasoning, disengagement data | 18M | see section 5 |

## 4. Data written by us, and the mistakes it taught us

We generated conversations with Qwen2.5-7B-Instruct (Apache-2.0) and with programmatic generators whose answers are correct by construction. Lessons, each found by looking at real replies:

1. **Templates create attractors.** Name-introduction templates taught that a message starting "uh …" is someone giving their name, so "uh im good" got "Nice name, Isabel!".
2. **Missing data creates attractors too.** After "idk", "hmm" or "ok" the model greeted again. The cause was measured, not guessed: the training data contained no example of what to say to such inputs, so the model fell back on its most common opening. Adding varied examples cut the rate of greeting replies on a held-out battery from 47% to 12%.
3. **A confident wrong step is worse than none.** With little arithmetic data the model learned the *format* of working but not the sums. Two-digit sums scored 0 of 20 in every variant (the tokenizer splits numbers inconsistently), so the final data teaches an honest "use a calculator" reply for those, and memorises small sums (up to 20; products up to 12) as a table.
4. **The teacher's output needs repair and filtering.** A strict JSON parser kept 41% of teacher conversations; a lenient fallback recovered the rest. A persona-leak filter removed replies like "I love Manchester United".

## 5. Evaluation of the chat model

**Method.** One hundred fixed prompts run through the C engine at the deployed numerics at temperature 0.3, graded by reading every reply. A prompt passes only if every reply is on-topic, grammatical and sensible; a false fact fails. For the final comparison the replies were shuffled (A/B/C) so the grader did not know which model wrote which.

**Integrity.** An audit found 13 of the first prompt set's questions in the training data; they were replaced. The synthetic-data topics overlapped the first set's subjects, so its scores are not topic-clean. A second set of 100 prompts was written before the later data, and teacher conversations mentioning its subjects are filtered out.

**Results on the fresh 100 prompts (strict, blind).**

| Round | Model | Pass /100 |
|---|---|---|
| 1 | first checkpoint / second / third | 16 / 31 / 27 |
| 2 | second checkpoint / **final (Major 1)** / same data at window 256 | 25 / 24 / 27 |

The same second checkpoint scored 31 in round 1 and 25 in round 2, so the grading noise is about ±5. **General chat quality did not change between the second checkpoint and the final model.** What changed is specific, and was measured with automatic tests that have checkable answers (their prompts and values differ from the training generators):

| Test | second checkpoint | final (Major 1) |
|---|---|---|
| Greeting-attractor rate on 90 inputs that must not get a greeting (lower is better) | 47% | 12% |
| Long recall: a fact, 1 to 9 unrelated questions, then asking for it (60 prompts) | 3 | **53** |
| Reasoning problems answered correctly (130) | 3 | 45 (42 more declined honestly, 43 confidently wrong) |

The long-recall result is the one the wider window buys: the same data at window 256 scores 16 of 60, the window-512 model 53, with 10 to 11 of 12 right at every distance up to nine intervening questions. It is a learned skill on the fact types in the training generator (names, places, pets, colours, foods) with unseen values, not memory of arbitrary information. A live check agrees: after a fact and six unrelated exchanges, "what was my name again?" gave "Your name is Orla." where the second checkpoint answered "Cow", a distractor from a later turn.

**What did not improve.** Simple facts stay near zero. Small sums are memorised only about 60% of the time ("7 + 8" can come back as 17), so the visible reasoning is a format, not a reliable computation.

### King-1 Preview: a server-only model with a 1,024-token memory (E15)

A second model, **King-1 Preview**, was tuned from the same pretrained checkpoint with a 1,024-token attention window, more long conversations, jokes, topic statements, "huh?" repairs and a small fact set (it is a long-memory variant of the same 43M model, not the larger model that was planned; that one does not exist yet). Its cache needs 15.2 MB, so it cannot run on the chip and is served only from the website, terminal chat and API.

| Test | Major 1 | King-1 Preview |
|---|---|---|
| Recall after 10 / 16 / 22 exchanges (about 400 / 650 / 900 tokens), 10 each | 6 / 0 / 0 | **8 / 7 / 9** |
| Jokes, 12 unseen phrasings | 4 | **9** |
| "huh?" repairs (10) | 0 | 4 |
| Ordinary requests refused (30) | 1 | 0 |
| Facts trained, asked in new words (30) | 10 | **6** |
| Facts never trained (31) | 4 | 5 |
| Arithmetic (130 problems) | 45 | **26** |

The longer memory works, and widening the window alone does not (7 of 30 against 6 with a header patch and no training). The added facts did not stick, and arithmetic got worse, so the preview is a better conversationalist over long chats and a worse calculator. Code requests are still mostly not declined. Details and caveats are in `docs/EXPERIMENTS.md` (E15).

### Fixes after release (E16)

A small follow-up round (about $0.39) targeted transcript failures: a shouted greeting ("YOOOOO") answered with a "message got scrambled" repair, and "can you code?" answered with an unrelated reply. After it, Major 1 handles 10 of 10 stretched greetings (was 9) and declines 7 of 8 coding-ability questions (was 0), with no change beyond noise on greeting loops (12%), long recall (52 of 60) or arithmetic (44 of 130). It refuses 2 of 30 ordinary requests (was 1). "wym"-style confusion is still not handled (0 of 8). The benchmark chart in section 6 was measured on the earlier checkpoint and was not re-run. The server also offers an experimental fixed King-1 to one account; it refuses 3 of 30 ordinary requests and is not public. See `docs/EXPERIMENTS.md` (E16).

### Major 1 Think: a short plan before every reply (E17 to E19)

**Major 1 Think** has the same architecture and file size as Major 1. Before each answer it writes a few short lines: what the user asks, anything they said earlier that matters, and the first words of the answer. It was tuned on rule-written plans and on filtered conversations from a teacher model (Qwen2.5-7B-Instruct). It is available on the website to signed-in accounts.

| Test | Major 1 | Major 1 Think |
|---|---|---|
| Long recall (60) | 52 | 56 |
| Conversation continuation checks (181) | 51 | 130 |
| Jokes (12) | 4 | 9 |
| Arithmetic (130) | 44 | 47 |
| Write-code requests declined (10) | 4 | 7 |
| Facts never trained (31) | 4 | 4 |

The continuation test was written for this work, and its checks are simple patterns (does the reply use the topic, does it ask something), so it measures staying on topic and not understanding. The plans improve routing; they are not reasoning. Recall is measured with old plans removed from the history, which the server does and the firmware does not yet do. Neither model understands serious or distressing messages, and replies to them can be badly wrong: do not rely on either for support, safety or medical questions. See `docs/EXPERIMENTS.md`.

## 6. Benchmarks against other small models

![Major 1 against small open models on four zero-shot benchmarks](benchmarks.png)

We scored Major and five small open models with one protocol: zero-shot multiple choice, each answer scored by its log-likelihood after the question, normalised by length (`acc_norm`), on the **full** test sets (ARC-Easy 2,376, ARC-Challenge 1,172, PIQA 1,838, HellaSwag 10,042). The same code ran on every model. Major was scored with its deployed numerics (2-bit weights, int8 KV cache). We checked the harness on GPT-2 and SmolLM2-135M, whose numbers match the published ones to within a point or so.

| Model | Params | ARC-E | ARC-C | PIQA | HellaSwag | Mean |
|---|---|---|---|---|---|---|
| **Major 1** | 43M | 36.2 | 23.0 | 57.2 | 28.8 | 36.3 |
| Major pretrained base (before chat tuning) | 43M | 35.1 | 24.5 | 56.4 | 28.5 | 36.1 |
| GPT-2 | 124M | 39.5 | 22.7 | 62.5 | 31.1 | 39.0 |
| Pythia-160M | 160M | 39.6 | 23.6 | 62.0 | 30.3 | 38.9 |
| SmolLM2-135M | 135M | 58.6 | 29.6 | 68.5 | 43.1 | 50.0 |
| LFM2-350M | 350M | 66.2 | 39.3 | 69.5 | 49.0 | 56.0 |
| Qwen2.5-0.5B | 494M | 58.7 | 32.4 | 70.0 | 52.1 | 53.3 |

Random guessing is 25% on ARC and HellaSwag and 50% on PIQA. **Major is at chance on ARC-Challenge and HellaSwag, and only a few points above it on ARC-Easy and PIQA.** It sits below GPT-2 and Pythia, which are older and larger, and far below the modern small models. Chat tuning did not change these scores (36.1 before, 36.3 after, well inside noise), which fits what we see in conversation: it learned to chat, not to know things.

Gemma 3 270M is not in the table because we did not run it. Google publishes 57.7 (ARC-E) and 67.7 (PIQA) at 0-shot, plotted solid in the chart, and 29.0 (ARC-C, 25-shot) and 40.9 (HellaSwag, 10-shot), plotted hatched because the shot counts differ from ours. These are the lab's numbers, not our measurements.

**What this does and does not show.**
- It is not a fair fight on effort: Major saw 1.6B tokens, the others report billions to trillions, and the SmolLM2, LFM2 and Qwen models are 3 to 11 times larger. The point is where a 13 MB, 2-bit model lands, not that the design is better.
- It measures knowledge and commonsense through answer likelihood, not conversation. Chat benchmarks that need an instruction-following model or a judge (IFEval, MT-Bench, AlpacaEval) were not run, so we make no chat-quality claim from this section. Section 5 holds the chat evidence.
- Standard errors are about 1 point on the larger sets and 1.3 to 1.4 on ARC-Challenge, so the small differences among the three Major rows are not meaningful.

## 7. Deployment

- **Host engine.** The ESP32 engine builds for a normal CPU with a two-thread row-parallel kernel; output is byte-identical to the single-thread engine at about 30 to 55 tokens/s. A chat is rebuilt exactly by feeding past turns, so reopening a chat continues it.
- **Export check (final model).** Parity with the PyTorch deployed numerics: logit error 3.5e-3, argmax agrees, top-5 overlap 0.995, greedy replies identical on 10 of 10 prompts, file 13.19 MB. **Board memory: PSRAM peak 7.65 MB against a 7.86 MB budget (97%)**, against about half that at window 256. It fits with about 3% headroom; the on-chip speed with the wider window was not measured (attention covers twice the positions).
- **On the chip.** The firmware boots in Espressif's QEMU with 8 MB octal PSRAM and a 16 MB flash image, and replies match the host engine. QEMU does not model timing; the device speed of about 530 ms per token is an estimate from the reference Needle 2 port on the same shapes, not a measurement.
- **King-1 Preview.** The same architecture with a 1,024-token window: 13.19 MB, but a 15.2 MB cache (7.86 MB of PSRAM available), so it is server only. Replies end on their own (median about 25 tokens; the longest of 100 was 311), so the reply ceiling is 320 tokens, default 256.
- **Interfaces.** A website (landing page, chat, API page and this paper), a full-screen terminal chat (`major-chat`: command palette, themes, arrow-key menus) and an OpenAI-compatible API. Accounts (username and password, no email) save chats across devices; the terminal chat requires an account, the website allows guests.

## 8. Cost

About US$25 in all. The main pretraining run (1.1B tokens, 2 h 08 min on an H100) cost US$9.15; each SFT cost US$0.25 to 0.70; the benchmark run on a GPU about US$2. GPU benchmarks early on cost US$1.48 and paid for themselves: removing graph breaks cut the cost per billion tokens from 31 to 7.4 dollars.

## 9. Limitations

- Facts are unreliable. This is the main limit and comes from the size of the pretraining corpus, not from the architecture.
- The grades are by one reader and carry about ±5 of noise; the first prompt set is not topic-clean.
- The reasoning is shown, not checked, and often wrong.
- Chat benchmarks that need an instruction-following model or a judge model (IFEval, MT-Bench, AlpacaEval) were not run.
- The 512-token window leaves about 3% of PSRAM spare on the target chip, and its speed there is unmeasured.
- No ablation says which of the added data helped.

## 10. What we would do next

1. Pretrain on far more tokens: knowledge scales with them, at about US$7.4 per billion, and the stable-phase checkpoint allows it.
2. Memorise more small facts (more repeats of the small-sum table) and measure on the board.
3. Flash a real board and measure speed with the 512-token window.
4. Ablate the data additions one at a time.

## Reproducing

`docs/NOTES.md` (sources and choices), `docs/EXPERIMENTS.md` (every run), `evals/` (prompts, tests, grades, replies), `tools/` (data builders, tests, benchmark and chart scripts). Model weights are not published yet.
