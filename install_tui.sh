#!/usr/bin/env bash
# Install the Major 1 terminal chat: python deps, the C engine, and a `major-chat` command.
#   ./install_tui.sh              install into ./.venv and put `major` in ~/.local/bin
#   PREFIX=/usr/local/bin ./install_tui.sh   choose another command directory
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
ROOT=$PWD
BIN="${PREFIX:-$HOME/.local/bin}"
say() { printf '\033[1m%s\033[0m\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

command -v python3 >/dev/null || die "python3 is required"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || die "python 3.9 or newer is required"
command -v cc >/dev/null || echo "note: no C compiler found; only the hosted-backend mode will work"

say "1/4  python environment"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet rich prompt_toolkit

say "2/4  engine"
if [ -n "$(ls models/major_v*.cact major_v*.cact major.cact 2>/dev/null)" ] && command -v cc >/dev/null && [ ! -x build/host/nd_serve ] && [ ! -x build/host/nd_chat ]; then
  if command -v cmake >/dev/null; then CMAKE=cmake
  else .venv/bin/python -m pip install --quiet cmake ninja; CMAKE=.venv/bin/cmake; fi
  "$CMAKE" -S host -B build/host -DCMAKE_BUILD_TYPE=Release >/dev/null
  "$CMAKE" --build build/host -j"$(nproc 2>/dev/null || echo 2)" >/dev/null
fi
if [ -x build/host/nd_serve ]; then echo "     engine: nd_serve (multi-thread)"; elif [ -x build/host/nd_chat ]; then echo "     engine: nd_chat"; else echo "     engine: not built (hosted mode only)"; fi

say "3/4  model"
FOUND=$(ls models/major_v*.cact major_v*.cact major.cact 2>/dev/null || true)
if [ -n "$FOUND" ]; then echo "     found: $(echo $FOUND)"
else echo "     no model file here: major-chat will use the hosted backend named in web/config.json (or --api URL)"; fi

say "4/4  command"
mkdir -p "$BIN"
cat > "$BIN/major-chat" <<LAUNCH
#!/usr/bin/env bash
exec "$ROOT/.venv/bin/python" "$ROOT/tools/major_tui.py" "\$@"
LAUNCH
chmod +x "$BIN/major-chat"
echo "     installed: $BIN/major"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "     note: $BIN is not on your PATH; add  export PATH=\"$BIN:\$PATH\"  to your shell profile";; esac
say "done. run:  major-chat        (options: --model major-v2  --temp 0.3  --max-new 120)"
