# Major: a 43-million-parameter chat model that fits in a microcontroller's flash

*Technical report. Every number is taken from `docs/EXPERIMENTS.md`, `docs/NOTES.md` or the files in `evals/`. Where something was not measured, this report says so.*

## Abstract

Major is an English chat model with 43.36M parameters and 2-bit weights. Its 13.19 MB file fits in the 16 MB flash of an ESP32-S3, and its working memory fits the chip's 8 MB of PSRAM, tightly. We use the Needle 2 architecture exactly, train it from random initialisation for about US$31 of rented GPU time, and always test the deployed numerics, not the full-precision weights. The model is good at short friendly conversation and weak at facts, arithmetic and anything that needs knowledge. On a blind, strict read of 100 fresh prompts it scores about 25 to 31 out of 100 (grading noise ±5). On standard zero-shot commonsense benchmarks it sits between GPT-2 and the smallest modern open models, far below models that saw hundreds of times more text (section 6). The public model, **Major 1**, was reached through four internal checkpoints. A second public model, **Major 1 Think**, has the same size and writes a short plan before every reply: it stays on topic far more often (67% against 26% of checks on prompts it never saw), and it knows no more facts. An experimental variant, **King-1 Preview**, has a 1,024-token memory and is not currently offered. This report describes what changed between them and what did not improve.

## 1. Goal and constraints

- **Target hardware:** ESP32-S3 with 16 MB flash and 8 MB PSRAM. The model partition is 13.76 MB; the KV cache and activations must fit in PSRAM.
- **Scope:** English chat and simple question answering. No code, no other languages, no heavy reasoning.
- **Budget:** a hard dollar limit on rented GPUs, raised by the owner several times. Spend is read from the cloud provider's billing report, not from our own estimates.
- **Honest evaluation:** test prompts must not have been seen in training, at the level of the question and (as we learned) of the topic.

## 2. Architecture

Needle 2 (Cactus Compute, Apache-2.0), reimplemented in PyTorch and checked against the released weights before any training: the released model loaded into our code matches an independent NumPy reference to 4.9e-7 relative error and the C engine to 1.7e-4, with the same argmax at every position.

- 27 layers, d_model 512, 8 query heads and 4 KV heads, head dimension 64, rotary positions. The attention window is a header field of the model file: 256 in the first checkpoints, **512 in Major 1 and Major 1 Think**.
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
| SFT, fourth: 512-token window, visible reasoning, disengagement data | 18M | see section 5 |
| SFT, small fixes: **Major 1** as released | 7M | see section 5 (E16) |
| SFT, plans before replies, in six runs: **Major 1 Think** | 66M | see section 5 (E17 to E19) |

## 4. Data written by us, and the mistakes it taught us

We generated conversations with Qwen2.5-7B-Instruct (Apache-2.0) and with programmatic generators whose answers are correct by construction. Lessons, each found by looking at real replies:

1. **Templates create attractors.** Name-introduction templates taught that a message starting "uh …" is someone giving their name, so "uh im good" got "Nice name, Isabel!".
2. **Missing data creates attractors too.** After "idk", "hmm" or "ok" the model greeted again. The cause was measured, not guessed: the training data contained no example of what to say to such inputs, so the model fell back on its most common opening. Adding varied examples cut the rate of greeting replies on a held-out battery from 47% to 12%.
3. **A confident wrong step is worse than none.** With little arithmetic data the model learned the *format* of working but not the sums. Two-digit sums scored 0 of 20 in every variant (the tokenizer splits numbers inconsistently), so the final data teaches an honest "use a calculator" reply for those, and memorises small sums (up to 20; products up to 12) as a table.
4. **The teacher's output needs repair and filtering.** A strict JSON parser kept 41% of teacher conversations; a lenient fallback recovered the rest. A persona-leak filter removed replies like "I love Manchester United".
5. **A wrong label teaches the wrong thing exactly.** The plans for Major 1 Think are written by rules. One rule often failed to find the fact a question pointed at, and then wrote "they have not told me" directly above the correct answer, in 1,518 examples against 522 correct ones. Recall fell to 41 of 60. After the rule was fixed, and memory examples were given more weight, it rose to 55.
6. **A teacher passes on its mistakes as well as its fluency.** Asked for simple facts inside conversations, the 7B teacher wrote that Lima is known for heavy rainfall (it is a desert city). Those conversations did not improve the fact tests.
7. **Held-out data leaks when training data is added later.** See the note on the continuation test in section 5.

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

### Fixes after release (E16)

A small follow-up round (about $0.39) targeted transcript failures: a shouted greeting ("YOOOOO") answered with a "message got scrambled" repair, and "can you code?" answered with an unrelated reply. After it, Major 1 handles 10 of 10 stretched greetings (was 9) and declines 7 of 8 coding-ability questions (was 0), with no change beyond noise on greeting loops (12%), long recall (52 of 60) or arithmetic (44 of 130). It refuses 2 of 30 ordinary requests (was 1). "wym"-style confusion is still not handled (0 of 8). An experiment with a 1,024-token window, King-1, is in `docs/EXPERIMENTS.md` (E15); it does not fit the chip and is not offered. See `docs/EXPERIMENTS.md` (E16).

### Major 1 Think: a short plan before every reply (E17 to E19)

*This part describes the first release, of 7 December 2026. The weights were replaced on 8 December; the next part has their results.*

Most of Major 1's bad replies had one cause: a word in the message triggered a stock answer, whatever the user meant. **Major 1 Think** has the same architecture, size and 512-token window, and is tuned from Major 1 to write a few short lines before it answers:

```
user: my name is Orla
...
user: whats my name?

Thinking:
- asks: they ask about my name
- remember: my name is orla
- key: Your name is Orla.
Answer: Your name is Orla.
```

`asks` restates the request, `about` (when needed) says what "it" refers to, `remember` copies the earlier message that matters, and `key` is the literal start of the answer, which the answer then repeats. The last one exists because an early version wrote sensible plans and ignored them; copying is something a small model does fairly well.

**Data.** The plans are written by rules from each conversation and its known answer, not by a teacher. The conversations are our earlier data, new generated sets for failures seen in real chats, and 10,633 conversations kept from 23,000 written by Qwen2.5-7B-Instruct. The filter removed the teacher's polished phrasing, its claims to be human, long replies and duplicates. Users' messages were varied in style (slang, typos, capitals, formal), and replies were not.

**History.** Only the reply being written has a plan. Old plans are removed from the context, because they filled the window: with plans left in, an early version recalled 26 of 60 facts.

| Test | Major 1 | Major 1 Think |
|---|---|---|
| Stays on topic: checks on prompts absent from training (123) | 32 (26%) | **82 (67%)** |
| Jokes, phrasings absent from training (9) | 3 | **7** |
| Trained facts asked in new words (30) | 7 | 13 |
| Write-code requests declined (10) | 4 | 7 |
| Long recall (60) | 52 | 56 |
| Arithmetic (130) | 44 | 47 |
| Topic statements handled (24) | 20 | 22 |
| Ordinary requests refused (30, lower is better) | 2 | 1 |
| "huh" / "wym" repairs (10 / 8) | 3 / 0 | 3 / 4 |
| Facts never trained (31) | 4 | 4 |

**How to read this.**
- The clear gain is staying on topic. The differences in recall, arithmetic, topic statements and refusals are small enough to be noise.
- **The continuation test was partly contaminated.** It has 181 checks, and on all of them the scores are 51 and 130 (28% and 72%). But 58 of them use prompts that later ended up in the training data, including every check on unfinished sentences ("well..."). The table uses the other 123. On those, the last two training runs added almost nothing (81 to 82).
- Those checks are simple patterns, such as whether the reply uses the topic and asks something. They measure staying on topic, not understanding. No blind read of 100 prompts was done for this model.
- 41 of the 130 arithmetic prompts are small sums that are in the training table on purpose, for both models. They test memorising, not calculating.
- We chose fixes by reading real chats and re-running the same tests several times, so some over-fitting to these tests is likely.

**It is not reasoning.** The plan says what kind of message this is and what to copy. It does not work anything out: asked "if 2 + 2 = 4, and 4 + 4 = 8, what is 8 + 8?", the model invents algebra. Poems are weak, and a wrong plan still leads to a wrong answer.

### The second Major 1 Think: facts, follow-ups and a calculator (E20 to E23)

The first release knew almost no facts, failed every short follow-up ("What about Germany?"), and guessed at sums. Three rounds of tuning added 30,000 fact examples, short follow-ups, and story problems. Arithmetic took two attempts. Written out in hundreds, tens and ones, three-digit sums came out right 4 times in 42: the method was usually right and one small step was wrong. So the engine now does the calculating:

```
user: what is 763 plus 918

Thinking: 763 + 918 = 1681
Answer: 763 plus 918 is 1681.
```

The model writes `763 + 918 =`, the engine fills in `1681`, and the model continues. It still has to choose the sum, copy the numbers and say the result, and it can get each of those wrong. The calculator uses whole-number arithmetic only and is part of the chip firmware, which builds with it but has not been run on a board.

| Test | Major 1 | First Think | **Second Think** |
|---|---|---|---|
| One-step maths, in wording absent from training (155) | 14 | 18 | **130** |
| Sums with three-digit numbers (42) | not run | not run | **40** |
| Problems with several steps (40) | not run | not run | 2 |
| Facts from training, asked in new words (225) | 10% | 12% | **80%** |
| Short fact follow-ups (39) | 7 | 0 | **27** |
| Facts absent from training (45) | not run | not run | 3 |
| Long recall (60) | 52 | 56 | 58 |
| Conversation checks (160) | 32% | **51%** | 47% |

**How to read this.**
- **The maths score belongs to the model and the calculator together.** Without the calculator the model would be guessing again.
- It learned the facts it was shown and nothing beyond them: 3 of 45 facts it was never shown.
- Problems with several steps mostly fail. It skips steps, and it ignores cents in prices.
- Conversation is slightly lower than in the first release. The gap is within what chance could explain, but we do not claim an improvement.
- Questioning a correct sum ("are you sure?") usually makes it start a different one.
- The tests are our own, small and automatic, and no blind read was done.

### Major 1 Flash: the same lessons without the plan (E24, E25)

On 9 December 2026 new weights replaced Major 1 under the name **Major 1 Flash**. In the sections above, "Major 1" means the first release. Flash has the facts, follow-ups and calculator of the second Think, and answers without a plan; only sums show their working.

| Test | First Major 1 | **Major 1 Flash** |
|---|---|---|
| One-step maths, in wording absent from training (155) | 14 | **142** |
| Sums with three-digit numbers (42) | not run | 42 |
| Problems with several steps (40) | not run | 14 |
| Facts from training, asked in new words (225) | 10% | **78%** |
| Facts absent from training (45) | not run | 3 |
| Short fact follow-ups (39) | 7 | **32** |
| Conversation checks (160) | 32% | **51%** |
| Long recall (60) | 52 | 54 |
| Its own name, asked in different ways (30) | 21 | **27** |
| Ordinary reply to an ordinary message after a sum (12) | 12 | 12 |

**What went wrong on the way.** Each of these came from the data we had made, and real chats found most of them.
- 98% of the training chats with a long history ended in a question about something the user had said. In any long chat the model then "remembered" things nobody had told it ("You said you live in Antarctica"). Long chats that end in ordinary messages fixed most of it.
- After a sum, the only messages it had seen that were not maths were doubts, so "thanks!" got "I worked it out again".
- The first fix had too many examples of "you haven't told me yet", and long recall fell from 49 to 34 of 60. That build was not released.
- It sometimes added a digit while repeating a result ("5 plus 6 is 110"), in 3 of 150 easy sums, and 5 of 150 for Major 1 Think. The engine now prevents this for both. Flash gets 146 of the 150 right.

**How to read this.** Flash is an equal blend of the weights of two runs. We tried two blends and kept the one that did better on some of these tests, so the scores may be slightly flattering. Asked for a name it was never given, it gets it wrong in 4 of 10 cases, usually by making one up. Chats longer than the 512-token window are still worse.

## 6. Benchmarks against other small models

![Major 1 and Major 1 Think against small open models on four zero-shot benchmarks](benchmarks.png)

We scored Major and five small open models with one protocol: zero-shot multiple choice, each answer scored by its log-likelihood after the question, normalised by length (`acc_norm`), on the **full** test sets (ARC-Easy 2,376, ARC-Challenge 1,172, PIQA 1,838, HellaSwag 10,042). The same code ran on every model. Major was scored with its deployed numerics (2-bit weights, int8 KV cache). Both Major rows were measured on 8 December 2026 with the weights released at that time. Major 1 Flash came a day later and was not benchmarked; the other models were measured two days earlier with the same code. The calculator plays no part here. We checked the harness on GPT-2 and SmolLM2-135M, whose numbers match the published ones to within a point or so.

| Model | Params | ARC-E | ARC-C | PIQA | HellaSwag | Mean |
|---|---|---|---|---|---|---|
| **Major 1** | 43M | 35.4 | 22.8 | 56.8 | 28.8 | 35.9 |
| **Major 1 Think** | 43M | 34.6 | 24.4 | 56.7 | 28.6 | 36.1 |
| Major pretrained base (before chat tuning) | 43M | 35.1 | 24.5 | 56.4 | 28.5 | 36.1 |
| GPT-2 | 124M | 39.5 | 22.7 | 62.5 | 31.1 | 39.0 |
| Pythia-160M | 160M | 39.6 | 23.6 | 62.0 | 30.3 | 38.9 |
| SmolLM2-135M | 135M | 58.6 | 29.6 | 68.5 | 43.1 | 50.0 |
| LFM2-350M | 350M | 66.2 | 39.3 | 69.5 | 49.0 | 56.0 |
| Qwen2.5-0.5B | 494M | 58.7 | 32.4 | 70.0 | 52.1 | 53.3 |

Random guessing is 25% on ARC and HellaSwag and 50% on PIQA. **Major is at chance on ARC-Challenge and HellaSwag, and only a few points above it on ARC-Easy and PIQA.** It sits below GPT-2 and Pythia, which are older and larger, and far below the modern small models. Chat tuning did not change these scores (36.1 before, 35.9 and 36.1 after, well inside noise), and neither did the facts and maths taught to Major 1 Think. That fits what we see in conversation: it learned to chat and to repeat what it was shown, not to know things in general.

Gemma 3 270M is not in the table because we did not run it. Google publishes 57.7 (ARC-E) and 67.7 (PIQA) at 0-shot, plotted solid in the chart, and 29.0 (ARC-C, 25-shot) and 40.9 (HellaSwag, 10-shot), plotted hatched because the shot counts differ from ours. These are the lab's numbers, not our measurements.

**What this does and does not show.**
- It is not a fair fight on effort: Major saw 1.6B tokens, the others report billions to trillions, and the SmolLM2, LFM2 and Qwen models are 3 to 11 times larger. The point is where a 13 MB, 2-bit model lands, not that the design is better.
- It measures knowledge and commonsense through answer likelihood, not conversation. Chat benchmarks that need an instruction-following model or a judge (IFEval, MT-Bench, AlpacaEval) were not run, so we make no chat-quality claim from this section. Section 5 holds the chat evidence.
- Standard errors are about 1 point on the larger sets and 1.3 to 1.4 on ARC-Challenge, so the small differences among the three Major rows are not meaningful.

## 7. Deployment

- **Host engine.** The ESP32 engine builds for a normal CPU with a two-thread row-parallel kernel; output is byte-identical to the single-thread engine at about 30 to 55 tokens/s. A chat is rebuilt exactly by feeding past turns, so reopening a chat continues it.
- **Export check (Major 1, before the E16 fixes).** Parity with the PyTorch deployed numerics: logit error 3.5e-3, argmax agrees, top-5 overlap 0.995, greedy replies identical on 10 of 10 prompts, file 13.19 MB. **Board memory: PSRAM peak 7.65 MB against a 7.86 MB budget (97%)**, against about half that at window 256. It fits with about 3% headroom; the on-chip speed with the wider window was not measured (attention covers twice the positions).
- **On the chip.** The firmware boots in Espressif's QEMU with 8 MB octal PSRAM and a 16 MB flash image, and replies match the host engine. QEMU does not model timing; the device speed of about 530 ms per token is an estimate from the reference Needle 2 port on the same shapes, not a measurement.
- **Major 1 Think.** The same file size and board memory as Major 1. The export passes the logit check (error 2.6e-3, argmax agrees), and greedy replies match PyTorch on 9 of 10 prompts, against 10 of 10 for Major 1; we have not found out why. A plan adds about 38 tokens to each reply (median): about a second on the server, and an estimated 20 seconds on the chip. On unreadable input the model can get stuck repeating letters inside the plan. The server removes old plans from the history and the firmware does not yet, so recall on the chip would be lower than in section 5. On the website, the terminal chat and the API it is available to signed-in accounts; guests use Major 1.
- **Interfaces.** A website (landing page, chat, API page and this paper), a full-screen terminal chat (`major-chat`: command palette, themes, arrow-key menus) and an OpenAI-compatible API. Accounts (username and password, no email) save chats across devices; the terminal chat requires an account, the website allows guests.

## 8. Cost

About US$31 in all, from the provider's bill. The main pretraining run (1.1B tokens, 2 h 08 min on an H100) cost US$9.15; each SFT cost US$0.16 to 0.70; the benchmark run on a GPU about US$2. GPU benchmarks early on cost US$1.48 and paid for themselves: removing graph breaks cut the cost per billion tokens from 31 to 7.4 dollars. Major 1 Think cost US$3.89, including US$0.57 for the teacher's conversations and US$1.22 lost to two failed launches: a crash that was retried seven times, and a time limit that expired during compilation. The work of 8 December cost US$1.97: the second Major 1 Think and its failed first attempt at larger sums, the same tuning for Major 1, and US$0.27 for new benchmark runs. The fact training before it ran on a free Colab GPU.

Major 1 Flash cost US$0.22 more, on 9 December.

## 9. Limitations

- **Neither model understands serious or distressing messages, and replies to them can be badly wrong. Do not rely on either for support, safety or medical questions.**
- Facts are unreliable. This is the main limit and comes from the size of the pretraining corpus, not from the architecture.
- The grades are by one reader and carry about ±5 of noise; the first prompt set is not topic-clean.
- The reasoning is shown, not checked, and often wrong. Major 1 Think's plans sort and copy. For maths it picks the sum and a calculator works it out; with more than one step it usually fails.
- The continuation test is small, pattern-based and was partly contaminated (section 5).
- Chat benchmarks that need an instruction-following model or a judge model (IFEval, MT-Bench, AlpacaEval) were not run.
- The 512-token window leaves about 3% of PSRAM spare on the target chip, and its speed there is unmeasured.
- No ablation says which of the added data helped.

## 10. What we would do next

1. Pretrain on far more tokens: knowledge scales with them, at about US$7.4 per billion, and the stable-phase checkpoint allows it.
2. Memorise more small facts (more repeats of the small-sum table) and measure on the board.
3. Flash a real board and measure speed with the 512-token window.
4. Ablate the data additions one at a time.
5. Write a new continuation test that no training set has touched, and check every training set against it automatically.
6. Remove old plans from the history in the firmware, and find out why one of ten greedy replies differs for Major 1 Think.

## Reproducing

`docs/NOTES.md` (sources and choices), `docs/EXPERIMENTS.md` (every run), `evals/` (prompts, tests, grades, replies), `tools/` (data builders, tests, benchmark and chart scripts). The weights are on Hugging Face: [Major 1 Flash](https://huggingface.co/theguywhosucks/major-1-flash) and [Major 1 Think](https://huggingface.co/theguywhosucks/major-1-think). They also come as GGUF, which no released llama.cpp or Ollama can run, because neither supports the architecture.
