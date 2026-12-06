#!/usr/bin/env bash
# Install the Major terminal chat from a source checkout: a Python environment, the `major-chat` command, and (if a model file is present) the local engine.
#   ./install_tui.sh                          put `major-chat` in ~/.local/bin
#   PREFIX=/usr/local/bin ./install_tui.sh    choose another command directory
# From PyPI instead:  pip install major-chat   (hosted server only, no local engine)
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
ROOT=$PWD
BIN="${PREFIX:-$HOME/.local/bin}"
say() { printf '\033[1m%s\033[0m\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

command -v python3 >/dev/null || die "python3 is required"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || die "python 3.9 or newer is required"

say "1/3  python environment and the major-chat package"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -e .

say "2/3  local engine (optional)"
MODEL=$(ls models/major-1.cact major-1.cact 2>/dev/null | head -1 || true)
if [ -n "$MODEL" ] && command -v cc >/dev/null; then
  if [ ! -x build/host/nd_serve ] && [ ! -x build/host/nd_chat ]; then
    if command -v cmake >/dev/null; then CMAKE=cmake
    else .venv/bin/python -m pip install --quiet cmake ninja; CMAKE=.venv/bin/cmake; fi
    "$CMAKE" -S host -B build/host -DCMAKE_BUILD_TYPE=Release >/dev/null
    "$CMAKE" --build build/host -j"$(nproc 2>/dev/null || echo 2)" >/dev/null
  fi
  echo "     engine built; model: $MODEL  (use: major-chat --local)"
else
  echo "     skipped (no models/major-1.cact here, or no C compiler): major-chat will use the hosted server"
fi

say "3/3  command"
mkdir -p "$BIN"
ln -sf "$ROOT/.venv/bin/major-chat" "$BIN/major-chat"
echo "     installed: $BIN/major-chat"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "     note: $BIN is not on your PATH; add  export PATH=\"$BIN:\$PATH\"  to your shell profile";; esac
say "done. run:  major-chat      (you will be asked to sign in or create an account; --help for options)"
