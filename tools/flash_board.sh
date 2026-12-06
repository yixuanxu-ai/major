#!/usr/bin/env bash
# Build the firmware, flash it and the model to a XIAO ESP32S3 Plus, then run
# the on-device benchmark.
#   tools/flash_board.sh /dev/ttyACM0 [major.cact]
# Needs ESP-IDF v5.5.x on PATH (. ~/esp/esp-idf/export.sh) and pyserial.
set -euo pipefail
PORT=${1:?usage: $0 <serial-port> [model.cact]}
MODEL=${2:-major.cact}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT/firmware/major_chat"
idf.py set-target esp32s3 >/dev/null
idf.py build
idf.py -p "$PORT" flash
# The model goes into its own partition ("model", 0x210000, 0xD20000 bytes).
python -m esptool --chip esp32s3 -p "$PORT" -b 921600 write_flash 0x210000 "$ROOT/$MODEL"
python "$ROOT/tools/board.py" --port "$PORT" --bench --prompts "$ROOT/evals/prompts_100.txt" \
       --limit 10 --out "$ROOT/runs/board_bench.json"
