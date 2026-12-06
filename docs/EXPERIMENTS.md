# EXPERIMENTS

Every run, its single main change, result and decision. Costs are Modal
in-function wall time × list price (runs/spend.jsonl), cross-checked with
`modal billing report`. Validation loss is mean next-token CE (nats) over the
held-out split of each source; "Q2" means evaluated with the deployed numerics
(CQ2/CQ4 weights, int8 KV, FP16 small tensors), which match the C engine.

## Budget ledger

| Item | Cost (USD) |
|---|---|
| GPU benchmarks (T4, H100; finding the compile/launch-overhead bottleneck) | 1.48 |
| Data preparation (25 CPU tasks, ~2.75B tokens) | 0.12 |
| E1–E3 5M debug runs | 0.86 |
| E6 45M pretrain, 1.1B tokens, H100, 2 h 08 min | 9.15 |
| E7 teacher synthesis (L4) + conversational prep | 0.24 |
| E7 chat SFT, 12M tokens (H100) | 0.66 |
| **In-function total** | **≈12.5** |
| **Modal billing report** (Dec 5 + Dec 6, includes start-up and image builds) | **≈13.3 of 15** |

Budget: US$15 (user, 2026-12-06): stay at $15, keep checkpoints resumable for a later top-up.

---

## E0: throughput benchmarks (H100 unless stated)

| Config | tok/s | $ / 1B tokens | Note |
|---|---|---|---|
| 5M, T4, eager | 24k | 6.25 | T4 has no BF16 tensor cores: emulated GEMMs, maths-kernel attention. Not a usable proxy. |
| 45M, eager, b32 | 43k | 27.5 | ~16k kernel launches/step: launch-bound |
| 45M, compile, b64+ckpt (QAT on) | 38k | 31.0 | compile hit 22 graph breaks (CQ codebook built from numpy inside the trace) |
| 45M, compile, b32 (breaks fixed) | 134k | 8.9 | constants hoisted to import time: 0 graph breaks |
| 45M, compile reduce-overhead, b32 | 142k | 8.4 | |
| 45M, compile, b128, QAT as tensor | **160k** | **7.43** | chosen: one compiled graph for the whole QAT ramp |

Decision: H100 is the cheapest per token (the model is memory-bandwidth bound,
and A100/L40S have proportionally less bandwidth per dollar). Compile takes
~6 min per graph, so training uses one graph (QAT mix passed as a tensor), with
the Inductor cache on the Volume.

## E1: 5M debug, full precision (baseline)
`d5m_fp`: debug5m (5.1M params), 100M tokens, b256×512, AdamW lr 3e-3, WSD (20% cooldown), no QAT.
- val mean **3.183** (FP). tinystories 2.233, fineweb_edu 3.876, chat_smoltalk 2.609.
- 1.18M tok/s, $0.27.

## E2: 5M debug, QAT (late ramp)
`d5m_qat`: as E1, but QAT ramped in from 5M to 20M tokens.
- val mean **3.324** (Q2): 0.14 nats (4.4%) above FP. Per source: +0.11 to +0.16.
- $0.31.
- Decision: QAT works end to end. The gap is the expected 2-bit capacity cost.

## E3: 5M debug, Needle-2-style QAT (from step 0 + int8 KV in training)
One change vs E2: the QAT schedule. Following the Needle 2 blog ("trains
against Cactus Quants from pretraining through post-training, weights,
activations, and KV cache alike"), QAT starts at step 0 (2M-token ramp) and the
int8 KV cache is simulated during training.
- val mean **3.332** (Q2) vs 3.324 for E2: no improvement (within noise).
- $0.28.
- Decision: the QAT start time doesn't matter at this scale. Keep from-start +
  KV8 for the 45M run anyway: it costs nothing in the single compiled graph
  and makes training numerics match the engine exactly.

## E4: 5M eval reading + eval-set contamination audit (no GPU)
**Replies (E2 model, 100 prompts, Q2).**
- Mostly grammatical fragments, rarely on-topic. Expected at 5M params and 100M tokens.
- Two data findings:
  1. smol-smoltalk's rewrite/constraint/summarise subsets taught the model to treat
     every message as an editing task ("Here's a revised version of the
     sentence…", "Your response should contain at least 3 bullet points").
     Action: a conversational-only subset `chat_smoltalk_conv` (magpie-ultra-short,
     everyday-conversations, openhermes-50k; 7.4M tokens) for SFT.
  2. For a QAT-trained model the "FP" column is worse than Q2 (3.45 vs 3.38):
     its weights adapted to quantisation, so Q2 is the number that matters.

**Contamination audit** (user asked that test prompts be truly unseen).
- Scanned all 127,958 chat training conversations with
  `tools/check_eval_contamination.py`:
  - **8 of 100 prompts occurred verbatim as user turns** ("Hi!", "What's your name?",
    "What is the capital of France?", "What is the sun?", "What is the largest
    ocean?", "What is the boiling point of water?", "What is gravity?", "Tell me a joke.").
  - 5 more occurred as the same question reworded (plants, tallest mountain,
    continents, seasons, saving money).
- All 13 reworded → `evals/prompts_100.txt` v2 (v1 kept as
  `prompts_100_v1_contaminated.txt`). Now 0 exact and 0 same-question matches.
  The 10 remaining fuzzy flags only share a sentence template with a different
  subject ("What is the opposite of *a cube*?") and were reviewed by hand.
- The synthetic-data generator drops any conversation that overlaps the eval
  prompts. All reported 100-prompt results from here on use v2.

## E5: 45M pretrain mid-run read (500M tokens, before cooldown/SFT; engine, Q2)
Exported `epoch_002.pt` (13.19 MB). Engine vs PyTorch Q2: max rel logit err
1.8e-3, argmax identical. 100 prompts (v2) via `nd_chat --board`, 2 min on the host.
- Grammar mostly good; **on-topic ≈ 15/100** (by reading). Simple facts mostly
  wrong. Small talk worst: greetings and feelings get unrelated monologues and
  invented personas; some "revised version of your sentence" habits remain.
- Held-out val (Q2) 2.426 and falling; held-out chat val falling too (no
  overfitting from the repeated chat sets).
- Decision: the evals show a small-talk / simple-Q&A gap, so generate synthetic
  small talk with a teacher (Qwen2.5-7B-Instruct, Apache-2.0; 12k conversations,
  decontaminated) for SFT. This is Needle's "data synthesised by a larger model" method.


## E6: 45M Needle 2 pretraining (the main run)
`m45_pt`: 43.36M params, 1.1B tokens, H100, 155k tok/s, $9.15 (2 h 08 min).
- AdamW β=(0.9, 0.95), lr 2e-3, wd 0.1, clip 1.0, batch 131k tokens (128×2 × 512),
  WSD: warmup 20M, constant, cosine cooldown over the last 20% (from 880M).
  QAT from step 0 with int8 KV. Mixture prose-heavy, shifting at the cooldown
  to chat/Q&A (smoltalk 3% → 17%).
- Q2 validation mean: 2.891 @100M, 2.638 @200M, 2.529 @300M, 2.472 @400M,
  2.426 @500M, 2.406 @600M, 2.386 @700M, 2.349 @800M, then the cooldown:
  2.322 @900M, 2.253 @1.0B, **2.189 @1.1B**. Per source at the end: tinystories
  1.48, chat_smoltalk 1.57, chat_everyday 1.34, cosmo_wikihow 2.10, fineweb_edu 3.03.
- Held-out chat loss fell throughout (no overfitting from repeating the small
  chat sets 5–17×; see the epochs table in the README).
- Checkpoints on the Volume: latest, best, epoch_001..004, **predecay.pt**
  (880M tokens: the restart point for a top-up).
- Replies at the final pretrained checkpoint (before SFT), read via the engine:
  fluent but rarely on-topic, many "revised version of your sentence" answers.

**Export check changed (finding).** The first export of the trained model failed
my 2e-3 logit tolerance (3.6e-3). Diagnosis with the independent NumPy
reference: with float KV, PyTorch and the reference agree to 8e-7 (the maths is
exact); with int8 KV, the reference and the C engine disagree *with each other*
by 3.7e-3. It is int8-KV rounding-boundary noise, not a bug. The export check
is now two-tier (exact 1e-5 with float KV; deployed 1e-2 with int8 KV plus
identical argmax, top-5 overlap >= 0.95, and greedy-reply agreement).

## E7: chat SFT + decoding (final model `major.cact`)
`m45_sft`: init from E6, chat-only packing at 256 tokens, loss on assistant
tokens, 12M tokens (~1.1 passes: conversational smoltalk 7.4M, everyday 0.5M,
OASST1 0.2M, Dolly 1.0M, **teacher-synthesised small talk 0.41M ×4**), lr 5e-4
cosine, QAT fully on + int8 KV. $0.66.
- Held-out assistant-token loss: chat_synth 1.81→1.72, smoltalk_conv 1.79→1.73,
  everyday 1.72→1.70, oasst 2.58→2.56, dolly 2.64→2.61 (4M→12M tokens).
- Teacher synthesis: Qwen2.5-7B-Instruct on an L4, 12,000 prompts, **only 4,909
  conversations survived** (parse failures 6,614 because the teacher used JSON
  variants my strict parser rejected; 37 dropped as eval-overlapping, 433
  duplicates). Parser made lenient and raw outputs now saved; not re-run
  (budget).
- **The 100-prompt read (all in `evals/results_major.md`)** (Q2, deployed engine,
  graded by reading; pass = every reply on-topic, grammatical, sensible; false
  facts fail):

  | Model / decoding | Pass (of 100) |
  |---|---|
  | 500M tokens, pretrain only, temp 0.7 | ~15 (rough read, not graded per prompt) |
  | 1.1B tokens + SFT, temp 0.7 | not graded per prompt (read: clearly worse than 0.3, 7 of 105 replies hit the length cap) |
  | 1.1B tokens + SFT, **temp 0.3** | **48** (graded per prompt, `evals/grades_major_t03.json`) |

  By category (temp 0.3, from the grades file): small talk 13/20, feelings 8/10,
  simple facts 6/25, explanations 3/15, advice/how-to 11/15,
  opinion/creative/multi-turn 7/15.
  Decoding is healthy: 3-gram repetition <= 1% at every setting; 7-9 of 105
  replies hit the 96-token cap.
- **Gate result: 48/100 on the 70/100 gate: not met.** What is missing is world
  knowledge (facts), which a 43M model gets from many more pretraining tokens
  (Needle 2 saw ~153B; we saw 1.1B, ~140x fewer).
- Decision: default sampling temp 0.3 in the engine, firmware and evals. Stopped
  paid work because the $15 budget is nearly spent (~$1.70 left). Not done on
  purpose: generating factual Q&A after reading the eval failures, because any
  topic list written now would be teaching to the test.

**Next steps if budget is added (in order of expected value):**
1. Continue pretraining from `predecay.pt` (Volume `runs/m45_pt/`) with a larger
   `--total-tokens --override-total` (README). ~$7.40 per extra 1B tokens.
2. Re-parse `chat_synth/raw_outputs.jsonl` is not available for this run; rerun
   synthesis with the lenient parser (~$0.25) for ~2x more small talk.
3. Repeat SFT + the 100-prompt read after each stage.

## E8: QEMU run of the final `major.cact`
Firmware `firmware/major_chat` (app 0x36900 bytes) + `major.cact` (13,192,335 B in
the 0xD20000 model partition), Espressif QEMU `-M esp32s3 -m 8M`, octal PSRAM,
16 MB flash, driven over TCP serial with `tools/board.py` (`--max-new 12`, 2 prompts).
- Boots, finds 8 MB PSRAM, mmaps the model, prints `model=major layers=27 d_model=512
  vocab=8192 window=256`, answers "Tell me the name of the capital city of France."
  with "The capital city of France is Paris." (this is the same reply as the host
  engine, as expected: same C code).
- PSRAM: 8,386,156 free at boot, 4,333,112 free after load (model working set
  ~4.05 MB), min free 4,333,008. Internal RAM: 319 KB free at boot, minimum 191 KB
  during chat. Chat task stack >= 14,460 of 16,384 bytes free; main stack >= 6,156
  of 8,192.
- QEMU timing (~75 s for 8-12 tokens) is the emulator's speed and says nothing
  about the device. Device speed is a labelled estimate only: ~530 ms/token
  (reference Needle 2 engine, same shapes) => a 35-token reply takes ~20 s.
  `tools/flash_board.sh` + `tools/board.py --bench` measure the real number.
- Note: the firmware image in this run was built before the default-temperature
  change (0.7 -> 0.3); the firmware's `/temp` command sets it at runtime, and the
  next `idf.py build` picks up the new default from `nd_chat.c`.

**Not done for the final model: FP (unquantised) replies.** The PyTorch CPU
generator (no KV cache) did not finish 105 turns in 35 minutes and was stopped.
The only FP-vs-Q2 comparison is therefore the 5M experiment (E1-E3): the QAT model's
FP eval was worse than its Q2 eval. The Q2 engine replies are the deployed ones and
are what the gate was graded on.

## E9: second round (extra US$5 granted): more pretraining + behaviour fixes
Trigger: the user chatted with the deployed model (web app) and reported, with transcripts:
the stock "I'm an AI, I don't have personal preferences" reply to "who are you?"; a bare
"yo" answered with an invented role-play ("You are a private investigator..."), then an
invented name/persona; "what do u do?" and "whatup bro" answered with garbage; a story
about "a girl" drifting to an owl and a correction ("wait wheres the girl?") ignored;
after a long robot-building message, "whats da captial of france?" answered inside the old
topic; and sentence completion ("france is a country in europe. its capital is") working
only as the exact pattern "capital of X is". Observed behaviours (user's words):
pattern completion strong, semantic grounding weak, continuation drift.

Budget: $5 granted on top of ~$1.7 left. Plan ~ $4.2 (continue pretraining) + ~$0.8 (SFT)
+ ~$0.5 (teacher data) = ~$5.5, ~$1.2 margin.

Changes, one group at a time but trained together because only one SFT fits the budget
(so effects are NOT separable; this is a limitation of the experiment design):
1. **Pretraining continued** `m45_pt2`: resumed from `predecay.pt` (880M tokens) with
   `--override-total 1.45e9`, same recipe; new run dir so the 1.1B checkpoints stay intact.
2. **chat_identity** (hand-written, 1,310 docs): name (Major), what it is, ESP32/2-bit/43M
   facts, limits, no body/family/favourites, short inputs ("yo", "sup", "ok", "lol", "?"),
   slang greetings ("whatup bro"), casual intros with invented names ("my name is uh dinhgus"),
   noisy variants of every question, greeting → name → follow-up paths.
3. **chat_reasoning** (programmatic, 2,119 docs): light visible working-out ("26 - 3 = 23.
   That leaves 23 cookies."), correct by construction. Requested by the user as *light* reasoning.
4. **chat_cloze** (270 docs): finish-the-sentence facts. Facts that the 100 eval prompts ask
   (France/Paris, sky, spiders, moo, boiling, ...) are excluded on purpose.
5. **chat_synth rebuilt** from saved raw teacher output: 4,933 -> 9,930 train docs. 54% of
   teacher outputs had failed the strict JSON parse (teacher wrote `{"role":"assistant":"..."}`);
   a tolerant parser recovers them. Filters: eval contamination on *every* user turn
   (new: an eval prompt contained inside a longer user turn), persona leaks (assistant claiming
   family/favourites/experiences; a 1-3 word opener answered with an invented topic), whole
   conversation must fit in 256 tokens.
6. **chat_followup** (teacher, new mode, 7,435 docs after filters): corrections ("wait where is
   the girl?"), "make it shorter", "what happened next?", "why?", reactions, noisy typing,
   abrupt topic changes.
7. **chat_context** (built from 5. and 6., 9,887 docs): topic-switch splices (a conversation
   about A, then an unrelated question; reply answers only the new question) and
   typo/slang noise on user turns.
All new sources checked with tools/check_eval_contamination.py: 0 exact, 0 near matches.

Finding while doing this: the **first SFT's `chat_synth` was only checked on the first user
turn**. The tightened checker later found a few conversations whose user turns contained
whole eval prompts (e.g. "Hello! What is the moon?"). Their effect on the 48/100 result is
probably small (a handful of ~5,000 conversations, most eval prompts still wrong) but the
number is not strictly clean; the E7 table should be read with that caveat. The E9 sets
are clean.

SFT2 mixture (repeats): smoltalk_conv 1, everyday 1, oasst 1, dolly 1, synth 2, followup 2,
context 1, identity 4, reasoning 2, cloze 4 = ~15.2M tokens/pass; 15M tokens, lr 5e-4 cosine.


## E10: results of the second round (`major2.cact`, 1.45B-token pretrain + SFT2)
Pretrain `m45_pt2`: final val 2.1605 (first run 2.189 at 1.1B); $4.60. SFT2 15M tokens, $0.23.
SFT2 held-out loss (assistant tokens): identity 0.29, reasoning 0.38, context 1.22,
followup 1.74, synth 1.69, smoltalk_conv 1.72.

**100 unseen prompts, Q2 engine, temp 0.3, graded by reading (judgement call, about +-5):**
  | Category | v1 (E7) | v2 |
  |---|---|---|
  | small talk (1-20) | 13/20 | 14/20 |
  | feelings (21-30) | 8/10 | 7/10 |
  | simple facts (31-55) | 6/25 | 6/25 |
  | explanations (56-70) | 3/15 | 6/15 |
  | advice/how-to (71-85) | 11/15 | 12/15 |
  | opinion/creative/multi-turn (86-100) | 7/15 | 8/15 |
  | **Total** | **48** | **53** |

Gate "70/100" **still not met**. 53 vs 48 is a small gain and within my grading noise. Newly
passing prompts: [6, 7, 11, 54, 57, 60, 64, 76, 77, 84, 90, 95]. Newly failing: [1, 19, 22, 41, 71, 83, 89]. Where it improved (newly passing: #6, #7 identity; #54 library, #57 sleep, #60 internet, #64 friendship explanations; #76 interview tips, #77 money, #84 hobby, #90 summer, #95 jokes, #11): identity, short explanations, advice and chat. Simple facts did NOT improve (see the table). Where it did not: world knowledge (planets, animals, geography, science explanations)
is still mostly wrong; that is the pretraining-scale limit.

**Replay of the user's transcripts (`evals/probes_multiturn.txt`, engine, temp 0.3):**
- Fixed: "yo" / "whatup bro" / "heya" / "yo whats good" answered as greetings (no more
  invented private investigator); "who r u" / "are you a person?" / "do u like pizza" answer as
  Major, no stock disclaimer; names are copied ("im zarvon" -> "Nice name, Zarvon!"); "whats the
  capital of france" -> Paris; "what is the biggest planet" -> Jupiter.
- NOT fixed: "my name is uh dinhgus" -> "Nice to meet you, Did you know that the longest letter..."
  (derails); "what do u do?" after "Hi major." -> unrelated; "whats da captial of france?" after
  the long robot message still answers inside the old topic; "france is a country in europe. its
  capital is" -> "France" (incomplete) and the Spain variant -> "Vilnius" (wrong); "what day
  comes after friday" -> garbage; "sup man" -> invented ocean topic; "so whats ur deal" -> garbage.
- Reasoning: it learned the *format* ("Let me work it out: 9 - 4 = ...") but not reliable
  arithmetic: "9 - 4 = 3", "6 times 7 ... 16" are wrong. Confident wrong steps are worse than
  no steps for the user; with 118k tokens of arithmetic a 43M model does not learn it.
- Caveat: "yo", "whatup bro", "what do u do" and the name-intro shape are in the training data on
  purpose, so those replays show the fix took; the "fresh variants" block of the probe file
  was not trained on and shows generalisation (mixed).

Spend: about US$18.7 of US$20 (Modal billing is authoritative; see the ledger).
Not done (no budget left to do it cleanly): ablating which of the seven data additions helped
(one SFT only), a third pretraining stage, a typo-augmented eval.

## E11 (disclosure): the 100-prompt eval is not topic-clean for v1/v2
`major/synth.py` TOPICS (used to prompt the teacher for chat_synth and chat_followup) contains
subjects that eval prompts also ask about: "why the sky is blue", "how bees make honey", "how rain
forms", "capital cities", "volcanoes", "recycling", "caring for houseplants", "a picnic", "tea",
"the moon and stars", "dinosaurs"... The contamination filters only removed exact or near-duplicate
*questions*, not the subject matter. So "unseen prompts" is true at the question level but not at
the topic level for v1 (chat_synth) and v2 (chat_synth + chat_followup). The 48 -> 53 comparison
and the passing "sky/bees/recycling/houseplant" items should be read with that in mind.
Remedy for v3: a fresh eval set (evals/prompts_v3.txt) written BEFORE the new data, and a keyword
filter that drops any new teacher conversation whose user turns contain an eval-topic keyword.

## E12: regression found by the user before SFT3 (training was NOT launched)
User transcript on major-v2: "uh im good" -> "Nice name, Isabel!"; "wtf. U good bro?" -> "Hi there! How's your day
going?"; "uh yea my hobby is ai engineering" -> "Hello, I'm Major. It's great to meet you."  ("it's looping on
greetings"). Cause, measured in the training data (major/identity.py), not guessed:
- 382 examples taught that a turn starting "uh ...", "im ...", "i'm ...", "it's ...", "i am ..." is a name
  introduction (templates I wrote for casual intros). "uh im good" matched "uh {name}".
- 0 examples showed a user ANSWERING the assistant's question; 1,105 greeting replies ended in "How's your day going?"
  with nothing after, so the model greeted again.
Fix (local only, nothing uploaded or trained): intro forms limited to explicit ones ("my name is", "call me", "they
call me", "this is"...); 700 new answer-to-question conversations (day/mood answers, hobby statements, vague
answers, "good, you?") whose replies move on instead of greeting; 200 repair examples ("wtf", "huh?", "u good bro?")
that apologise and recover; a guard that drops conversations with two greeting replies in a row;
identity repeats in SFT lowered 4 -> 2. False name-intros in the data: 382 -> see counts in the log.

## E13: third pretraining stage + SFT3 (v3), and the fresh-set result
**Pretrain 3** (`m45_pt3`, resumed from `m45_pt2/latest.pt`, 1.45B -> 1.63B tokens, cosine from 2e-3 to 2e-5, $1.63): Q2 validation mean 2.1605 -> **2.1335**; every source improved (fineweb 3.002 -> 2.962, smoltalk 1.540 -> 1.515).
**SFT 3** (`m45_sft3`, 16M tokens, $0.24): mixture smoltalk_conv 1, everyday 1, oasst 1, dolly 1, synth_t 2, followup_t 2, followup1 2, knowledge 3, context3 1, identity 2, reasoning 3, fix 3 (new: verified arithmetic, recall, mishaps, keyboard mash, unclear input, meta, drafts, empathy, abstention), cloze 4. Held-out losses all fell (identity 0.44 -> 0.25, reasoning 0.38 -> 0.31, fix 0.57 -> 0.39). Export: parity ok (logit err 3.2e-3, argmax agree, greedy identical 10/10), 13.19 MB fits flash.
**Fresh 100 prompts (`evals/prompts_v3.txt`, written before the v3 data), graded blind** (replies shuffled A/B/C per prompt, graded by reading, strict: false facts fail, every turn of a multi-turn prompt must pass):

| Model | Pass /100 | prompts the v3 data was meant to fix (18) | other prompts (82) |
|---|---|---|---|
| v1 | 16 | 3 | 13 |
| v2 | **31** | 11 | **20** |
| v3 | 27 | 12 | 15 |

By category (v1 / v2 / v3): greetings 3/9/9, feelings 2/6/4, facts 1/3/1, explanations 2/0/2, how-to 3/6/2, creative 3/1/2, multi-turn 1/2/4, informal 1/4/3.
- **v3 did not beat v2** (27 vs 31, inside the +-5 grading noise but not better). v2 over v1 (31 vs 16) is a real gain. Gate 70/100: far.
- v3 wins on multi-turn and recall ("what was my name again" -> "Your name is Priya"), identity ("are you chatgpt" -> Major), the cat/coffee reply, George Washington. It loses on feelings ("test tmrw and im stressing" -> "hey there! what's your first question?"), how-to, and has new oddities (a keyboard-mash example leaked into "my brother is annoying" -> "Did he smudge them?").
- **Arithmetic:** the verified-sum *format* is used but the values are wrong ("20 + 10 = 30, then 30 + 7 = 40"; "2+2 = 3, then 2+2 = 4"). A 43M model with ~0.1M tokens of arithmetic learns the format, not the skill (same finding as E10).
- Probable cause of the regression: 13 chat sources, several of them template-generated (fix, context3, identity, reasoning), shifted the mixture toward patterns that fire on unrelated inputs. Not ablated (budget).
- Decision: v2 stays the default. v3 is in the selector, labelled experimental. `prompts_100` replies for v3 were generated (`runs/v3eval/p100_v3.jsonl`) but not graded.
Spend: Modal billing for Dec 6 UTC about US$19.50; with Dec 5, about US$20.6 in total.

## E14: v4 (user-reported failures -> targeted data, visible reasoning, 512-token memory)
Trigger: the owner chatted with v3 and reported (with transcripts): greeting loops after minimal input ("idk", "uh idk", "yes", "hmm"), ignored offers ("Want me to suggest something?" -> "uh, sure!" -> "That's okay!"),
the apology repair firing on plain statements ("thinking about writing a poem" -> "Oops, my bad"), an invented name after a teasing greeting ("hi how are you ya dinguas" -> "Nice to meet you, Dr. Rachel Kim!"), repeated follow-up
questions, no real answer to "guess my favourite dessert" or "i'm bored, tell me something fun to do", arithmetic, and forgetting earlier turns. Requests: show the reasoning in the apps, improve it slightly, higher context.

**Diagnosis first (measured, not guessed).** Greeting-style replies to non-greeting user turns were present in the data only in identity/context3 templates and were *legitimate* there (replies to "yo", "morning bro"). The cause was an
*absence*: no training example for what to say to minimal/disengaged inputs, so the model fell back to its most common opener. Data added (all programmatic, checked against both eval sets and a held-out battery):
`chat_disengage` (unsure/filler/laugh/bored/"nothing much"/thanks, cold and after a joke/fact/tip/mood/poem), `chat_offers` (accept an offer and deliver, bored suggestions, guessing games, varied food follow-ups, teasing greetings),
`chat_tinymath` (every small fact: + and - to 20, x to 12, in "Thinking: ... Answer: ..." form), `chat_longctx` (fact, 3-11 natural exchanges, then recall; 150-450 tokens apart), and reasoning/arithmetic rewritten to the
Thinking/Answer format. Two-digit sums were 0/20 in every variant (the tokenizer splits numbers inconsistently), so they were replaced by an honest "use a calculator" reply instead of a confident wrong answer.

**Attention window.** Major's window is 256 tokens (a ring-buffer KV cache), so after ~8 exchanges early turns are invisible. The window is a header field, so the SFT was run with `--config-json '{"kv_window":512}'` and 512-token rows.
Board memory with window 512 (host harness): PSRAM peak 7.65 MB of a 7.86 MB budget (97%), against about half that at 256. It fits, with ~3% headroom; on-chip speed will be somewhat slower (attention over 2x the positions, not measured).

**New automatic tests** (checkable answers, seeds and values differ from the training generators): `evals/battery_attractor.txt` (90 inputs that must not get a greeting back; the exact phrasings are held out of training),
`evals/reasoning_test.txt` (130 problems), `evals/longrecall_test.txt` (60 prompts: fact, 1-9 unrelated questions, ask for it back).
Caveat: the long-recall prompts use the same *kinds* of facts as the training generator (names, cities, pets, colours, fruit) with unseen values, so this measures a learned skill on those fact types, not recall of arbitrary information.

| Model | greeting-attractor rate (lower is better) | long recall /60 | reasoning correct /130 (honest decline / confidently wrong) |
|---|---|---|---|
| v1 | 2% (v1 had the lowest score on the fresh 100 prompts, 16/100) | n/a | n/a |
| v2 | 47% | 3 | 3 (0 / 127) |
| v3 | 37% | 13 | 2 (0 / 128) |
| variant a (v3 data + disengage + fix + new reasoning, window 256) | 20% | 12 | 24 (0 / 106) |
| variant b | 18% | n/a | 18 |
| variant c | 14% | n/a | 24 (0 / 106) |
| control (final data, window 256) | 7% | 16 | 41 (40 / 49) |
| **v4 (final data, window 512)** | 12% | **53** (10-11 of 12 at every distance up to 9 fillers) | **45** (42 / 43) |

**Fresh 100 prompts, blind (replies shuffled A/B/C), strict:** v2 25, v4 24, control 27. In an earlier round on the same set v2 scored 31, so the grading noise is about +-5 and **general chat quality did not change**; the gains are in the targeted behaviours.
v4 is worse than v2 on simple facts (0 vs 3 of 25 in this round; facts were already near zero and a single answer moves it). Small sums are memorised only about 60% of the time (e.g. "7 + 8" can come back as 17), so the visible working is not reliable.

**Export check (v4):** parity ok (logit error 3.5e-3, argmax agree, top-5 overlap 0.995), greedy replies identical 10/10, 13.19 MB, fits flash.
Live check through the public API: after a fact and six unrelated exchanges, "what was my name again?" -> v2 "You told me your name is Cow." (a distractor), v4 "Your name is Orla."
Spend for this round: three SFT variants $0.66, final pair $0.87 (window 512 $0.50, control $0.37).


## E15: King-1 Preview (1,024-token memory, jokes, topic statements, "huh?" repairs, a few facts)
Trigger: owner transcripts. "i'd like a good joke" -> "Hello! How can I help you today?", "i was thinking about aerospace dynamics" -> "Hey, good to see you!", "huh?" drifting, "write hello world in python" -> a greeting; requests for a longer context, longer replies, and "a bit of factual stuff". The owner also warned against "raising examples" until the model "keeps rejecting".

**Data (all programmatic, `major/king.py`).** `chat_kjokes` (40 short jokes, requests, "another one", laugh/groan replies), `chat_ktopics` (80 topics x 15 phrasings; replies ask about the topic and assert nothing), `chat_krephrase`, `chat_kfacts` (about 50 hand-checked facts, 20 capitals),
`chat_longctx2` (fact, 10-24 exchanges, up to 1,000 tokens, then recall; fillers sampled from the teacher pool), and `chat_fix` rebuilt with 100 code-decline examples (was 40; 220 was tried and cut back on the owner's warning). After de-duplication and the held-out filters the sets are small: jokes 1,025 conversations, topics 2,691, repairs 327, facts 500 (16k tokens), long context 3,377.
Facts weight 1 of 48 (a tiny set would otherwise repeat about 45 times). Held out of training (`evals/king_heldout.txt`, enforced by the builder and by a leak assertion in `tools/make_king_tests.py`): every phrasing, topic and fact in the tests.
**Training.** Same recipe as v4 (init from the pretrained checkpoint, QAT from step 0, 20M tokens) with `--seq-len 1024 --batch 64 --config-json '{"kv_window":1024}'`. First attempt crashed at the first evaluation (`KeyError: chat_longctx2`: new sources were not registered in `major/data.py`), after about $0.6; fixed, and resumed from the step-117 checkpoint (`--resume latest`). Total for the round $0.89 (Modal billing report), the last of the owner's $4.
Export: parity ok (logit error 3.5e-3, argmax agrees, top-5 overlap 1.0), greedy replies identical 8/10, 13.19 MB. **The board check fails by design**: a 1,024-token cache needs 15.2 MB of PSRAM against 7.86 MB, so this model is server only.

| Test (n) | Major 1 | King-1 Preview |
|---|---|---|
| Recall after 10 / 16 / 22 filler exchanges, about 400 / 650 / 900 tokens (10 each, window 1,024 vs 512) | 6 / 0 / 0 | **8 / 7 / 9** |
| Same fact types, 1-9 fillers (60) | 53 | 52 |
| Jokes, 12 unseen phrasings (reply contains a trained joke, not a greeting) | 4 | **9** |
| Topic statements, 24 held-out topics (not a greeting) | 21 | 21 |
| "huh?" repairs (10) | 0 | 4 |
| Code requests declined (10) | 1 | **1 (not fixed)** |
| **Ordinary requests refused (30; guard against over-refusal)** | 1 | **0** |
| Facts trained, asked in new words (30) | 10 | **6** |
| Facts never trained (31) | 4 | 5 |
| Arithmetic test (130) | 45 | **26** |
| Greeting-attractor rate (90) | 12% | 13% |

Honest reading: the memory gain is real and large (the 1,024 window with no training did nothing: 7/30 vs 6/30, header patch only). Jokes and repairs improved. **The facts did not take** (6 vs 10 in trained wording) and the model still invents answers for facts it never saw ("the capital of Sweden is Warsaw").
**Arithmetic regressed** (26 vs 45), probably because the reasoning data's share of the mixture shrank and the sequence length doubled; not isolated (no budget for a control). Code requests are still mostly not declined. The scorer is strict (a reply that ends "What's on your mind?" counts as a greeting), so some topic "failures" are fair replies.
No general chat grading was repeated. The owner's transcripts now go: joke request -> a joke; "i was thinking about aerospace dynamics" -> "Sounds good! Take it step by step..." (engaged, not a greeting).
**Reply length.** On 100 prompts with a 400-token allowance the models stop on their own: median 25 tokens (Major 1) and 23 (King-1 Preview), longest 311 and 223, none hit the cap, none repeated (3-gram repeat > 0.4). The default reply ceiling is therefore raised to 256 (maximum 320, was 120 and 240).
**Known issue found after release (owner transcript):** King-1 Preview answers the all-caps stretched greeting "YOOOOO" with "Hmm, the end of that message got scrambled. Could you send it again?" (Major 1 answers it normally; "yooooo", "heyyyyy", "hiiiii" are fine on both). The keyboard-mash repair from `chatfix` was learned too broadly. Fix needs data, not code: all-caps and stretched greetings ("YOOOOO", "HEYYYY", "OMG", "LOLLL") paired with ordinary friendly replies, as contrast to the mash set. Not done: the training budget is spent.


## E16: fixes for the transcripts ("YOOOOO", "can you code?", "wym", thinking display)
Trigger (owner transcripts on King-1 Preview): "YOOOOO" -> "the end of that message got scrambled", "can you code?" -> an unrelated ESP32 reply, "wym tray another one?" -> nonsense. The owner gave 50 cents ("fix all of this") and warned again against a model that "keeps rejecting".
**Data (`major/kfix.py`, source `chat_kfix`, 1,183 conversations after the held-out filter):** stretched and shouted greetings and reactions get ordinary replies (contrast to the keyboard-mash repair that over-fired); "wym"-style confusion after an offer restates the offer, otherwise asks to rephrase; questions about coding ability get the plain decline. Held out of training and used as tests: the owner's three lines, plus 25 new phrasings (`evals/king_test.*`, categories stretched / wym / code_ability).
**Training:** short continuations (7M tokens, lr 2e-4, same mixture with reasoning and tiny-math weighted up to protect arithmetic): King-1 from the Preview checkpoint at 1,024 tokens ($0.16) and Major 1 from the v4 checkpoint at 512 tokens ($0.23). Round total about $0.39; running total $23.46 against the owner's $23.57 cap.
Export checks: Major 1 parity ok, greedy identical 10/10, still fits the board (PSRAM peak 7.65 MB of 7.86 MB); King-1 parity ok, 9/10 identical (board overrun by design).

| Test | Major 1 before | Major 1 after | King-1 Preview | King-1 EXP (fixed) |
|---|---|---|---|---|
| Stretched / shouted greetings (10) | 9 | **10** | 8 | **10** |
| "can you code?" family (8) | 0 | **7** | 0 | **8** |
| Write-code requests declined (10) | 1 | 4 | 1 | 3 |
| "huh" repairs (10) | 0 | 3 | 4 | 2 |
| "wym" after an offer (8) | 0 | **0** | 2 | 3 |
| Jokes (12) | 4 | 4 | 9 | 8 |
| Facts trained, new wording (30) | 10 | 7 | 6 | 9 |
| Facts never trained (31) | 4 | 4 | 5 | 3 |
| **Ordinary requests refused (30)** | 1 | **2** | **0** | **3** |
| Recall, 1-9 fillers (60) | 53 | 52 | 52 | 52 |
| Recall at 1,024 (10 / 16 / 22 fillers) | - | - | 8 / 7 / 9 | 8 / 6 / 9 |
| Arithmetic (130) | 45 | 44 | 26 | 28 |
| Greeting-attractor rate (90) | 12% | 12% | 13% | 9% |

**Decision.** The fixed Major 1 replaced `major-1` (old file archived as `models/archive/major-1-v4.cact`): the targeted failures improved, nothing else moved beyond noise, and refusals went from 1 to 2 of 30 ("can you help me with my homework" and "what is the internet" are declined with a code message; one prompt of difference, but the same family of error the owner warned about). The fixed King-1 did **not** replace the Preview: it refuses 3 of 30 ordinary requests ("can you help me with my homework", "can you help me plan a trip", "write me a haiku"), because the "can you ...?" coding questions generalised. It is served as **king-1-exp** to the Yixuan account only (`RESTRICTED` in `web/server.py`; other accounts and guests do not see it and get 404).
**Not fixed:** "wym" (0/8 and 3/8; the replies drift), write-code requests (mostly not declined), facts, arithmetic on King-1 (still 26 to 28 vs 45). A better fix needs contrast data ("can you help me with X" -> a helpful reply) and a new budget.
**Benchmarks:** the chart and table in the paper were measured on the earlier Major 1 checkpoint (v4) and were not re-run for this update.
**Interface changes in the same round:** web thinking header "Thought for N s" (timed, saved with the message, folds after the answer, clickable); terminal "Thought for N s" header, gray, clickable and ctrl+t; reply ceiling 320; `/mouse`.
