#!/usr/bin/env bash
# Run the real major_chat firmware in Espressif's QEMU (esp32s3 machine),
# configured like the XIAO ESP32S3 Plus: 16 MB flash (model at 0x210000),
# 8 MB octal PSRAM. The UART console is served on TCP so tools/board.py can
# drive it:
#   sim/run_qemu.sh major.cact            # boots, serial on localhost:5555
#   python tools/board.py --tcp localhost:5555 --bench --prompts evals/prompts_100.txt --limit 3
# QEMU is NOT cycle-accurate: its timings say nothing about device speed.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
MODEL=$(realpath "${1:-$ROOT/major.cact}")
PORT=${QEMU_PORT:-5555}
QEMU=${QEMU:-$HOME/esp/qemu/qemu/bin/qemu-system-xtensa}
[ -f "$HOME/esp/qemu/ldpath" ] && export LD_LIBRARY_PATH="$(cat "$HOME/esp/qemu/ldpath")${LD_LIBRARY_PATH:-}"
FW="$ROOT/firmware/major_chat/build"
OUT="$ROOT/sim/out"
mkdir -p "$OUT"

size=$(stat -c %s "$MODEL")
if [ "$size" -gt $((0xD20000)) ]; then
  echo "model $size bytes exceeds the 0xD20000-byte model partition" >&2; exit 3
fi
# Merge bootloader + partition table + app (offsets from the IDF build) and the
# model into one 16 MB image.
(cd "$FW" && python -m esptool --chip esp32s3 merge_bin --fill-flash-size 16MB \
   -o "$OUT/flash.bin" @flash_args 0x210000 "$MODEL" >/dev/null)
# Default eFuse block for an ESP32-S3 rev 0.3, as `idf.py qemu` writes it.
python - "$OUT/efuse.bin" <<'PY'
import sys, os
sys.path.insert(0, os.path.join(os.environ["IDF_PATH"], "tools"))
from idf_py_actions.qemu_ext import QEMU_TARGETS
open(sys.argv[1], "wb").write(QEMU_TARGETS["esp32s3"].default_efuse)
PY
exec "$QEMU" -M esp32s3 -m 8M \
  -drive file="$OUT/flash.bin",if=mtd,format=raw \
  -drive file="$OUT/efuse.bin",if=none,format=raw,id=efuse \
  -global driver=nvram.esp32s3.efuse,property=drive,value=efuse \
  -global driver=timer.esp32s3.timg,property=wdt_disable,value=true \
  -global driver=ssi_psram,property=is_octal,value=true \
  -nic user,model=open_eth -nographic -monitor none \
  -serial tcp::"$PORT",server=on,wait=on
