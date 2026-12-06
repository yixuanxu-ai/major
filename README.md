# major: a tiny chat model for the XIAO ESP32S3 Plus

`major` is a 43M-parameter English chat model with the exact **Needle 2**
architecture (Simple Attention Network: Hadamard MLP, GQA + RoPE, engram
memory, 4-lane hyper-connections, tied 8192-token embedding, 27 × 512, CQ2).
It is trained from random initialisation with quantisation-aware training and
runs fully on an ESP32-S3: weights memory-mapped from flash (13.2 MB), KV cache
in PSRAM (3.9 MB), 256-token sliding window.

See `NOTES.md` for sources and design choices, `EXPERIMENTS.md` for every run
and its cost, and `evals/` for the 100 fixed prompts.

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


## Chat web app (NiceGUI over Tailscale)
`app/chat_app.py` runs one `nd_chat` engine process per browser tab (the same C
engine as the ESP32, built for the host) and streams replies. Tailnet-only.

    .venv/bin/python -m pip install nicegui
    app/run.sh            # starts the app on 127.0.0.1:8088 and runs
                          # `sudo tailscale serve --bg --set-path /major http://127.0.0.1:8088`
    app/run.sh stop

Then open https://main.tail8c8f14.ts.net/major/ from any device on the tailnet.
Model selector in the page header: `major-v2` (default; `major.cact`, the latest) and `major-v1`
(`major_v1.cact`); changing it starts a new chat. Settings (temperature, max tokens) apply on "New chat". Limits: 6 concurrent chats,
idle chats are closed after 15 minutes.

The app runs as a systemd user service (`~/.config/systemd/user/major-chat.service`): it restarts on
failure and on login, and always loads `major.cact` as the default. To start at boot without a login:
`sudo loginctl enable-linger $USER`. After replacing `major.cact`, `systemctl --user restart major-chat`.


### Chat UI (dark, Gemini-style) and serving speed
`app/chat_app.py` is the front end: black background with `#0f0f0f` rail and pill input (tokens from the
reference page in `ref/major-1/`), the Major 1 banner top-left above the chat list, model selector
(major-v3 / v2 / v1, whichever `.cact` files exist), per-browser chat history, Stop button, Settings
(temperature, reply length). Reopening a chat or switching its model rebuilds the engine and replays the
history with `/feed`, which restores the context exactly (`tests/test_chat_feed.py`).
It serves from the **host** engine (`build/host/nd_serve`: `-O3 -march=native`, row-parallel GEMV via
`nd_parallel_rows`, `--threads 2`), not the board simulation: 43 -> 62 tokens/s on this 2-core i5 (3-4
threads are slower on 2 physical cores). The simple earlier UI is kept as `app/chat_app_simple.py`.
Browser smoke test: Playwright + Chromium are in the venv/`.cache` (libs unpacked without root).


### Web UI v2 (plain HTML/CSS/JS) - replaces the NiceGUI page
`web/` is the site: `index.html`, `css/app.css`, `js/*.js` (ES modules, no build step), fonts (Inter, JetBrains Mono),
and `assets/logo/` (below). `web/server.py` (FastAPI) only serves the files and streams `POST /api/chat` as NDJSON from
the C engine (`nd_serve --threads 2`); the browser keeps chats in `localStorage` and sends the history so the engine can be
rebuilt exactly with `/feed`. Run: `python web/server.py` (127.0.0.1:8088). The systemd user service `major-chat` runs it;
tailscale serve strips `/major`, and every URL in the page is relative. The NiceGUI versions are kept in `app/` as legacy.

Look: black/white, hairlines, mono micro-labels, square controls; the Major mark's two pieces drive the loader and the
intro; streaming text fades in per chunk with a block caret; Ctrl+K new chat, Ctrl+B sidebar, Esc stop.

Logo set (traced from `ref/major-1/Major 1.png`: `python tools/trace_logo.py && python tools/render_icons.py`),
in `web/assets/logo/`: `wordmark` (mark + MAJOR 1), `wordmark-major` (no "1"), `text` / `text-major` (no mark), `mark`,
each as `-white` and `-black` on transparent plus `currentColor`; `wordmark-pill-{white,black}`; `icon-{dark,light}`;
`mark-parts.svg` (the two pieces, for animation); `png/` has 1600 px transparent PNGs, `icon-512/192`, `apple-touch-icon`,
`favicon-32`. Playwright test scripts used for the screenshots are not part of the repo.

### Terminal chat (TUI) and white paper
`./install_tui.sh` installs it (python deps, the engine, and a `major-chat` command in ~/.local/bin); then run `major-chat`, or `python tools/major_tui.py [--model major-v2] [--temp 0.3]`. It is a terminal chat in the website's style (black and white, mono,
the Major mark as the reply marker and loading spinner). It runs the same C engine as the web UI. Commands: `/new`, `/model [id]`,
`/temp x`, `/len n`, `/help`, `/quit`; Ctrl+C stops a streaming reply and keeps the context. Up-arrow recalls earlier prompts.
The technical report is `docs/WHITEPAPER.md` (v3 results are marked as pending until it is evaluated).
