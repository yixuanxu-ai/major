# NOTES: sources, undocumented details, and the choices made

## Where the architecture comes from

Ranked by authority. Every architectural detail in `major/model.py` is taken
from one of these, not from memory.

1. **Released weights and format.** `Cactus-Compute/needle2` on Hugging Face
   (Apache-2.0): `config.json`, `needle2.cact` (v3 container, tag
   `0x05E12A83`, engine 2.0.4), `tokenizer/tokenizer.model`.
2. **Training/export source at the matching version.**
   `cactus-compute/cactus` tag `v2.0.4`: `needle/model/architecture.py`,
   `quantize.py`, `export.py`, `tokenizer.py`. This is the last line that
   writes v3 with the plain `d1/d2/d3` Hadamard MLP. `main`/`legacy` are
   Needle 3 (learned Kronecker factors, conditioning, conv taps, v4 format),
   so they were **not** used.
3. **ESP32 engine.** `andrisgauracs/needle-2-esp32` (Apache-2.0), vendored in
   `engine/`, with its NumPy reference `tools/ref_forward.py`.
4. **Blog and paper.** `cactuscompute.com/blog/needle-2` describes the design
   but gives few training details. arXiv 2607.18363 is a *different*,
   attention-only SAN study; only its optimiser controls informed choices here.

Parity proven before any training (`tools/parity_needle2.py`): the released
Needle 2 weights loaded into the PyTorch model match the NumPy reference to
4.9e-7 relative and the C engine to 1.7e-4 relative, with identical argmax at
every position.

## Architecture as implemented (= Needle 2)

- Vocab 8192 SentencePiece BPE, tied embedding, embedding × sqrt(d).
- 27 layers, d_model 512, 8 query heads / 4 KV heads, head_dim 64, RoPE
  half-split, theta 1e5, per-head ZCRMSNorm on q and k (shared 64-dim scale).
- Attention output gated by sigmoid(gate_proj(x)). Sandwich norm. Residual
  gate sigmoid(g), g init 0.
- Hadamard MLP: `d3 ⊙ H·silu(d2 ⊙ H·(d1 ⊙ x))`, H = orthonormal Walsh(512),
  d1 = d2 = 1, d3 = 0.02 at init.
- Engram at layers 2 and 15: orders (2, 3), 2 heads per order, 4 tables ×
  8192 slots × 128, multiplicative uint32 hash (seed 0x9E3779B9, prime
  0x01000193), key/value projections, 4-tap causal conv with dilation 3,
  injected with gate sigmoid(⟨rms(x), rms(k)⟩/√d).
- mHC with 4 lanes: φ_pre/φ_post/φ_res read the RMS-normalised flattened
  lanes; Sinkhorn with 20 iterations; lane offsets (8·onehot − 4, −4·(1 − onehot));
  b_res init 4·I; a init 0.01.
- Sliding window 256 (from the `.cact` header `kv_window`).
- CQ quantisation: Hadamard(128)-rotated groups, unit-normalised,
  Lloyd–Max Gaussian codebook (`RandomState(0)`, 400k samples, 200 iters),
  FP16 group norm. Widths `embedding=4, mhc=4, default=2` (verified tensor by
  tensor in `needle2.cact`). FP16 for norms, diagonals, gates, mHC a/b, taps.
- The total is 43.36M parameters without the two probe heads (the released
  44.9M includes the contrastive and confidence heads, which a chat model does
  not need).

## Undocumented or ambiguous points, and the choice made

| Topic | What the sources say | Choice |
|---|---|---|
| Pretraining recipe (optimiser, LR, batch, schedule) | Not published for Needle 2 (only a 115B proprietary corpus + 38B post-training) | AdamW β=(0.9, 0.95), wd 0.1 on matrices only (not embedding, engram tables, norms, diagonals, gates, mHC a/b, taps), grad clip 1.0, BF16 autocast with FP32 master weights and FP32 residual lanes. LR 3e-3 (5M) / 2e-3 (45M), batch ~131k tokens, seq 512. |
| LR schedule | Spec: warmup + cosine | **WSD** (warmup, constant, cosine-shaped cooldown over the last 20%), also selectable as `--schedule cosine`. Reason: the user wants to top up the budget later; WSD keeps `predecay.pt` so training can continue without re-warming a fully decayed model. |
| Training sequence length vs window | Window 256 at inference; training length not stated | Train at T=512 with the 256 sliding-window mask, so the model has seen positions past the window as the engine runs them. |
| Document packing | v2.0.4 has `make_causal_packing_mask` | Packed rows with a document mask (no attention, engram n-gram or engram conv tap across EOS); targets after EOS ignored. |
| QAT schedule | Blog: "trains against Cactus Quants from pretraining through post-training" | QAT from step 0 (short ramp), straight-through estimator, mix passed as a tensor so torch.compile builds one graph. E3 showed no difference vs a late ramp at 5M. |
| Activation quantisation | Upstream fake-quantises activations to A8 | **Not used.** The ESP32 engine computes activations in float, so A8 QAT would only add a train/deploy mismatch. |
| KV cache | `kv_bits=8`; the engine stores symmetric int8 per head vector after RoPE | Simulated in training (`--qat-kv8`) and always on in Q2 evaluation. |
| MTP head | v2.0.4 has a training-only multi-token-prediction block | Not used (costs ~1/27 extra compute; benefit at this budget unproven). |
| Probe heads (contrastive, confidence) | Needed for tool retrieval / calling | Dropped (chat model). The engine handles their absence. |
| Engram n-gram at document start | Hash uses zero padding; masked by `ngram_ok` | Same: rows from before the sequence/document are zeroed. |
| Sinkhorn convergence | 20 iterations; rows not exactly stochastic | Kept at 20 (bit-compatible with the engine). |
| ESP-IDF component for the engine | The reference firmware's CMake needs a `needle` component that is not in the repo | Wrote `firmware/major_chat/components/needle`. |
| Chat format | Needle uses ChatML markers in its vocab | `<|im_start|>role\n…<|im_end|>\n`. Conversations are tokenized as one string (one leading dummy space); the engine encodes continuations without the dummy prefix so ids match. |

## Data

English only; prose plus chat and Q&A; no code, other languages or heavy
reasoning (user direction). All sources are streamed (`streaming=True`).

| Source | HF id | Licence | Use |
|---|---|---|---|
| FineWeb-Edu | `HuggingFaceFW/fineweb-edu` `sample-100BT` | ODC-By 1.0 | pretrain |
| Cosmopedia | `HuggingFaceTB/cosmopedia` `web_samples_v2`, `stories`, `wikihow`, `openstax` | Apache-2.0 | pretrain (dropped `auto_math_text`, `khanacademy`, `stanford`) |
| TinyStories | `roneneldan/TinyStories` | CDLA-Sharing-1.0 | pretrain |
| Simple English Wikipedia | `wikimedia/wikipedia` `20231101.simple` | CC BY-SA 3.0 / GFDL | pretrain |
| smol-smoltalk | `HuggingFaceTB/smol-smoltalk` | Apache-2.0 | chat (dropped `self-oss-instruct`, `longalign`, and items failing filters) |
| everyday-conversations | `HuggingFaceTB/smoltalk` `everyday-conversations` | Apache-2.0 | chat |
| OASST1 | `OpenAssistant/oasst1` | Apache-2.0 | chat: English, best-ranked reply at each turn |
| Dolly 15k | `databricks/databricks-dolly-15k` | CC BY-SA 3.0 | Q&A (open/general/closed QA, brainstorming, creative, classification) |

Filters (`major/data.py`):
- **Language:** non-ASCII share above 3% is dropped (typographic quotes and dashes allowed).
- **Code:** regex for fences, `def`/`import`/`#include`, braces, `=>`, etc.
- **Maths:** LaTeX markers, or more than 10% digits/operators.
- **Dedup:** exact, on normalised text, per worker.
- **Validation hold-out:** by content hash (0.3% of text documents, 3% of chat), so
  duplicates of validation documents can never enter training.
- **Chat length:** examples are trimmed to the longest prefix of whole
  user→assistant turns that fits in 256 tokens; anything that can't fit is dropped.

Note on share-alike licences: Simple Wikipedia and Dolly are CC BY-SA 3.0.
Whether model weights are a derivative is debated; flagged here in case it
matters for publishing.

## XIAO ESP32S3 Plus limits (verified)

- Reference port: 13.1 MB model flash, 3.5 MB PSRAM KV cache, 256-token
  context, 534 ms/token at 240 MHz (README of `needle-2-esp32`). Our host
  harness reproduces the KV figure: PSRAM peak 3.89 MB with released weights
  (KV 3.54 MB + scales + engram history + logits).
- Partition table: app 2 MB at 0x10000, model 0xD20000 (13.76 MB) at
  0x210000. The `major` export is 13.19 MB (no probe heads).

## Simulation: what QEMU emulates and what it doesn't

Espressif QEMU `esp_develop_9.2.2_20260417`, machine `esp32s3`, run by
`sim/run_qemu.sh` with a 16 MB flash image (bootloader, partition table, app,
model at 0x210000), `-m 8M` PSRAM in octal mode (`ssi_psram is_octal`), and
the default eFuse block of a rev 0.3 chip (the one `idf.py qemu` writes).

**Emulated, and exercised by our runs:**
- Dual-core Xtensa LX7 with FreeRTOS SMP (the second-core GEMV worker runs).
- The SPI flash and the cache MMU, so `esp_partition_mmap` of the 13 MB model
  partition really maps it.
- The octal PSRAM size and heap regions, so allocations against the 8 MB limit
  are real.
- The internal SRAM heap and its fragmentation, task stacks and the
  high-water marks we report, the UART console, timers and eFuse.

**Measured in QEMU** with the full-size released Needle 2 blob (same tensor
shapes as `major`):

| Measurement | Value |
|---|---|
| PSRAM free after load | 4,333,112 of 8,386,156 bytes (4.05 MB used) |
| Internal SRAM free after load | 209 KB (minimum 160 KB over a session) |
| Chat task stack | ≥14,292 of 16,384 bytes always free, so ~2.1 KB used |
| Main task stack | ≥6,108 of 8,192 bytes free |

Boot, `/bench` and a full chat turn (prefill, sample, stop) complete without
faults.

**Not emulated:**
- Timing: QEMU is not cycle-accurate. It has no flash or PSRAM latency or
  bandwidth model, no cache-miss cost, no 240 MHz clock, and no real
  dual-core parallel speed-up, since TCG interleaves the cores on the host.
  The emulated `/bench` (1,241 ms/token) says nothing about device speed and is
  not reported as such.
- PSRAM chip identification and timing calibration (the real octal-mode pitfalls
  in the reference README).
- USB-Serial/JTAG console routing, RF and peripherals (unused).
- The data-cache size and line settings in `sdkconfig` (they affect only real
  speed).

**Device speed: an estimate, not a measurement.** ~530 ms/token at 240 MHz.
`major` has exactly Needle 2's shapes and bit widths, and the reference port
measured Needle 2 at 534 ms/token on this chip. Our model is slightly lighter
(no confidence-pool work per layer). Run `tools/flash_board.sh` to measure it.


## Final result (see EXPERIMENTS.md E6-E8)
- Model: Needle 2 architecture exactly, 43.36M params, `major.cact` 13.19 MB
  (flash partition 13.76 MB; PSRAM working set ~4.05 MB).
- Trained 1.1B tokens (Needle 2: ~153B) + 12M-token chat SFT, $13.3 of $15.
- **Acceptance gate "70/100 on-topic grammatical Q2 replies": NOT MET. 48/100**
  (graded by reading all 100; `evals/results_major.md`). Small talk and feelings
  mostly work (21/30); simple facts and explanations mostly fail (9/40);
  advice 11/15, opinion/creative/multi-turn 7/15; the gap is world knowledge from far fewer training tokens.
- Parity: PyTorch vs NumPy reference 8e-7-1e-6 (float KV); PyTorch Q2 vs C
  engine 2.5e-3 max relative logit error with int8 KV (the reference and engine
  differ from each other by 3.7e-3, so this is int8-KV rounding, not a bug);
  greedy replies identical in 9/10 prompts.
- Default sampling temperature 0.3 (chosen by reading 0.7 / 0.3 / greedy on the
  same 100 prompts; it is a deployment setting, not a trained value).
- Teacher-synthesised small talk (Qwen2.5-7B-Instruct, Apache-2.0): only 4,909
  of 12,000 conversations parsed; the parser is now lenient and raw outputs are
  saved for next time.
