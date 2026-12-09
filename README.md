# Major: a tiny chat model for tiny hardware

Major is a 43M-parameter English chat model with the exact **Needle 2** architecture (Hadamard MLP, GQA + RoPE, engram memory, 4-lane
hyper-connections, tied 8192-token embedding, 27 x 512), trained from random initialisation with quantisation-aware training. At 2 bits per weight
the file is 13.2 MB, so it runs on an ESP32-S3: weights memory-mapped from flash, KV cache in PSRAM (7.65 MB of a 7.86 MB budget with the 512-token window).

There are two models of the same size: **Major 1 Flash** (called Major 1 until 9 December 2026) answers straight away, and **Major 1 Think** writes a short plan first. Both are good at short friendly chat, know a limited set of facts, and use a small built-in calculator for sums (`engine/include/nd_calc.h`). Read **`docs/WHITEPAPER.md`** (also on the website at `/paper/`) for what it can and cannot do, with every number and its caveats.

| | |
|---|---|
| Chat in a terminal | `pip install major-chat` then `major-chat` (account required), or `./install_tui.sh` from this checkout |
| Website | landing page, chat with accounts, API docs, paper: `web/` (plain HTML/CSS/JS), served by `web/server.py` |
| API | OpenAI-compatible `POST /api/v1/chat/completions`, `GET /api/v1/models` (docs at `/api/`) |
| Model files | on Hugging Face: [Major 1 Flash](https://huggingface.co/theguywhosucks/major-1-flash) and [Major 1 Think](https://huggingface.co/theguywhosucks/major-1-think) (13.2 MB each) |
| Notes and every experiment | `docs/NOTES.md`, `docs/EXPERIMENTS.md`; fixed prompts, tests and grades in `evals/` |

## Layout

```
major/            PyTorch model, CQ quantisation, .cact I/O, data, training, eval, export
  model.py          Needle 2 SAN (op-for-op with the C engine)
  cq.py             Cactus-Quants (bit-exact with the exporter) + QAT
  cact.py           .cact v3 reader/writer
  data.py           streaming prep, filters, dedup, hold-out, resumable loaders
  train.py          pretrain / SFT loop, QAT, WSD/cosine, atomic checkpoints, resume
  sample.py         chat generation mirroring the engine's sampler
  evals.py          val loss per source (FP + Q2), 100 prompts, repetition rate
  export.py         checkpoint -> .cact, then parity + board-budget verification
engine/           C99 engine (from needle-2-esp32) + nd_chat.c free-text chat mode
host/             host CLIs: nd_dump (logits), nd_chat (chat + ESP32-S3 budget harness)
firmware/major_chat/  ESP-IDF app for the board (serial chat console)
sim/run_qemu.sh   real firmware in Espressif QEMU (16 MB flash, 8 MB octal PSRAM)
tools/            parity vs released Needle 2, board client, flash script, references
modal_app.py      Modal: data prep (CPU), benchmark, training, evaluation (GPU)
tests/            unit, quantisation/export, engine parity, chat parity, resume, overfit
```

## Setup

```bash
python3 -m venv --without-pip --system-site-packages .venv   # or a normal venv
.venv/bin/python -m pip install torch numpy sentencepiece datasets zstandard pytest cmake ninja modal
# released Needle 2 assets (tokenizer is reused; weights only for the parity test)
mkdir -p assets/needle2/tokenizer && for f in needle2.cact config.json LICENSE tokenizer/tokenizer.model tokenizer/tokenizer.vocab; do
  curl -sL -o assets/needle2/$f https://huggingface.co/Cactus-Compute/needle2/resolve/main/$f; done
export PATH=$PWD/.venv/bin:$PATH
cmake -S host -B build/host -DCMAKE_BUILD_TYPE=Release && cmake --build build/host -j
```

## Test (local, no GPU)

```bash
.venv/bin/python -m pytest -q tests                                         # 19 tests
.venv/bin/python tools/parity_needle2.py assets/needle2/needle2.cact build/host/nd_dump
```

Covers:
- every layer
- CQ bit-exactness against the released codebook
- tokenizer against the engine
- the `.cact` round trip
- PyTorch Q2 forward against the C engine
- PyTorch chat generation against the engine chat mode (greedy and sampled)
- kill/resume, which is bit-exact
- single-batch overfit

## Data (Modal CPU workers, streamed, tokenized ahead into Volume shards)

```bash
.venv/bin/python -m modal run modal_app.py::prep_all --total-tokens 3e9
```

## Train

All runs resume automatically from `latest.pt` on Modal timeout, preemption
or retry. Checkpoints go to the `major-vol` Volume: `latest.pt` every 20 min,
`epoch_NNN.pt` every `--epoch-tokens`, `best.pt`, and `predecay.pt` (before
the WSD cooldown).

```bash
# throughput / cost benchmark
.venv/bin/python -m modal run modal_app.py::bench_run --gpu H100 --preset needle2 --batch 128 --compile

# pretraining (exact command used: runs/m45_pt.args)
.venv/bin/python -m modal run --detach modal_app.py::train_run --gpu H100 --timeout-h 3 \
  --args "$(cat runs/m45_pt.args)"

# resume explicitly
... --args "$(cat runs/m45_pt.args) --resume latest"      # or --resume epoch=2 / best / predecay path

# continue with more budget: resume from before the cooldown with a larger total
... --args "$(cat runs/m45_pt.args | sed 's/--total-tokens 1.1e9/--total-tokens 3e9/') \
            --resume /vol/runs/m45_pt/predecay.pt --override-total"

# chat SFT (exact command: runs/m45_sft.args)
.venv/bin/python -m modal run --detach modal_app.py::train_run --gpu H100 --args "$(cat runs/m45_sft.args)"
```

Local CPU training works the same way, e.g. `python -m major.train --preset tiny --data runs/data_local --run runs/x --total-tokens 3e4 --batch 4 --seq-len 128 --dtype fp32`.

## Evaluate

```bash
.venv/bin/python -m modal run modal_app.py::eval_run --run m45_sft --ckpt latest --gpu H100
# or locally:  python -m major.evals --run runs/m45_sft --ckpt latest --data runs/data_local
```

Writes `val.json` (per source, FP and Q2), `replies.jsonl`/`replies.md` (100
prompts, FP and Q2 replies) and `summary.json` (repetition rate, runaway rate).

## Export

```bash
modal volume get major-vol runs/m45_sft/latest.pt runs/m45_sft/latest.pt
.venv/bin/python -m major.export --ckpt runs/m45_sft/latest.pt --out major.cact
```

The export fails unless all of these hold:
- the file fits the 0xD20000-byte model partition
- engine logits match the PyTorch Q2 forward (relative error < 2e-3, identical argmax)
- a chat turn runs within the board budgets

## Chat on the host (same engine as the board)

```bash
./build/host/nd_chat major.cact --board               # interactive; /reset
./build/host/nd_chat major.cact --board --prompts evals/prompts_100.txt --out runs/engine_replies.jsonl
```

`--board` enforces the XIAO budgets and exits non-zero on any overrun:
- flash 0xD20000 (13.76 MB)
- PSRAM 7.5 MB (8 MB minus 512 KB for IDF)
- internal SRAM 320 KB
- 16 KB stack, with a guard page

It reports peak PSRAM, SRAM and stack.

## Simulate (real firmware in QEMU)

```bash
. ~/esp/esp-idf/export.sh                     # ESP-IDF v5.5.6
cd firmware/major_chat && idf.py set-target esp32s3 build && cd ../..
sim/run_qemu.sh major.cact &                  # serial console on localhost:5555
.venv/bin/python tools/board.py --tcp localhost:5555 --max-new 16 --prompts evals/prompts_100.txt --limit 2 --out runs/qemu.json
```

QEMU is not cycle-accurate. Its timings are **not** device speed; see
`NOTES.md` for what is and isn't emulated.

## Flash and benchmark the real board

```bash
. ~/esp/esp-idf/export.sh
tools/flash_board.sh /dev/ttyACM0 major.cact    # build, flash app + model, run benchmark
.venv/bin/python tools/board.py --port /dev/ttyACM0     # then chat in any serial terminal at 115200
```

The benchmark writes `runs/board_bench.json`: measured ms/token, heap and
stack high-water marks, and replies to the first 10 prompts.

**Estimated** device speed (not measured): ~530 ms/token. The architecture,
tensor shapes and bit widths are identical to Needle 2, which the reference
port measured at 534 ms/token on this chip at 240 MHz. A 20-token prompt plus a
40-token reply is therefore about 30 s.


## Website and server

`web/` is a static site (landing page, chat, API docs, paper) and `web/server.py` (FastAPI) serves it and streams replies from the C engine
(`nd_serve --threads 2`, one generation at a time). Run `python web/server.py` (127.0.0.1:8088). All URLs in the pages are relative, so it also works behind a reverse
proxy under a path prefix (the prefix may be stripped). The server speaks plain HTTP: put it behind your own TLS and access control before exposing it.

- **Models.** `major-1` (Major 1 Flash; the id stays the same so that programs and saved chats keep working) and `major-1-think` (same size, writes a short plan before every reply). Both use the calculator (`CALC` in web/server.py). Major 1 Think is served only to signed-in accounts, and the website shows it greyed out to guests (`ACCOUNT_ONLY` in web/server.py); API calls need the account's bearer token. `king-1-exp` is an experimental build listed in `RESTRICTED` (web/server.py): it is shown and served only to the accounts named there. Older ids (`major-v2` and so on) are accepted and mapped to `major-1`. Replies are capped at 320 tokens (default 256).
- **Accounts.** Sign up with a username and password (no email, no recovery). Chats sync to the account; guests keep chats in the browser. Accounts live in
  a SQLite file (`var/accounts.db`, git-ignored): scrypt password hashes, bearer tokens stored only as hashes, failed logins rate-limited, chats size-capped.
- **The current link.** `web/config.json` holds the backend URL. The static site (`tools/build_site.py` builds `site/` for GitHub Pages; the workflow in `.github/workflows/pages.yml` stays dormant until
  you set the repo variable `PAGES_ENABLED=true`) and the terminal chat both read it, so changing one file re-points them. A static site can only chat if the backend at that link is reachable from the visitor's browser. CORS allows `https://yixuanxu-ai.github.io` (set `MAJOR_CORS` to change it).
- **API.** OpenAI-compatible and stateless, streaming or not. Replies that show their working carry a `reasoning` field next to `content`.

```
curl $BASE/api/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"model":"major-1","messages":[{"role":"user","content":"whats the capital of france"}]}'
```

Tests: `pytest tests/test_accounts.py` (accounts) plus the model tests above. The logo set is traced from `brand/major-1.png` (`tools/trace_logo.py`, `tools/render_icons.py`).

## Terminal chat (`major-chat`)

A full-screen app (it redraws correctly when the window is resized) that needs an account.

```
pip install major-chat        # hosted server only
major-chat                    # first run: sign in or create an account
./install_tui.sh              # from a checkout; with models/major-1.cact present, `major-chat --local` runs the engine offline
```

Type `/` for the command palette and use the arrow keys: `/model` (`major-1`, `major-1-think`), `/theme` (six colour themes, default `noir`), `/temp` and `/length` (reply settings), `/resume` (saved chats), `/new`, `/whoami`, `/logout`, `/quit`. Up and down (and the mouse wheel) scroll the chat, `ctrl+p` and `ctrl+n` recall earlier prompts, `ctrl+c` stops a reply. Replies that think show a gray "Thought for N s" line: click it or press `ctrl+t` to fold or unfold. Major has no reasoning-effort control, so there is no `/effort`.
Replies that show their working are drawn with a dim "reasoning" line above the answer. Publish a new release: `python -m build && python -m twine upload dist/*`
(the package is `major_chat/`, config in `pyproject.toml`).

## Benchmarks against other small models

`tools/bench_lm.py` scores any model zero-shot on ARC-Easy, ARC-Challenge, PIQA and HellaSwag with one protocol (answer log-likelihood, length-normalised, full test sets);
`modal_app.py::bench_models` runs it on a GPU and `tools/make_chart.py` draws the chart in the paper. Major is scored with its deployed numerics (2-bit weights, int8 KV).

## License

AGPL-3.0 (see `LICENSE`). Third-party parts keep their own licenses: see `NOTICE.md`.
