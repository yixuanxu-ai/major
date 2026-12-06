#!/usr/bin/env python3
"""major-tui: a terminal chat for Major 1, in the style of the website (black, white, hairlines, mono).

    python tools/major_tui.py [--model major-v2] [--temp 0.3] [--max-new 120]

Runs the same C engine as the web UI (build/host/nd_serve). Commands: /new  /model [id]  /temp x  /len n  /help  /quit.
Ctrl+C while a reply is streaming stops it (the engine is restarted and the chat is re-fed, so context is kept).
"""
from __future__ import annotations

import argparse
import codecs
import os
import re
import subprocess
import sys
import time

from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.formatted_text import HTML
from rich.console import Console
from rich.live import Live
from rich.text import Text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = next((p for p in (os.path.join(ROOT, "build", "host", n) for n in ("nd_serve", "nd_chat")) if os.path.exists(p)), None)
def _find(name):
    for d in ("models", ""):
        if os.path.exists(os.path.join(ROOT, d, name)):
            return os.path.join(ROOT, d, name)


MODELS = {n: _find(f) for n, f in (("major-v3", "major_v3.cact"), ("major-v2", "major_v2.cact"), ("major-v1", "major_v1.cact")) if _find(f)}
import json
import urllib.request
import uuid


def current_link() -> str:
    """The current chat backend: $MAJOR_API, else web/config.json (the same pointer the website uses)."""
    if os.environ.get("MAJOR_API"):
        return os.environ["MAJOR_API"].rstrip("/")
    try:
        return json.load(open(os.path.join(ROOT, "web", "config.json"))).get("api_base", "").rstrip("/")
    except Exception:                                       # noqa: BLE001
        return ""


class Remote:
    """Same interface as Engine, but asks the hosted backend (POST <link>/api/chat, NDJSON). History is sent with every request."""

    def __init__(self, link, model, temp, max_new):
        self.link, self.model, self.temp, self.max_new = link, model, temp, max_new
        self.hist, self.cid = [], "tui" + uuid.uuid4().hex[:12]

    def feed(self, user, assistant):
        self.hist.append([user, assistant])

    def ask(self, text):
        body = json.dumps({"chat_id": self.cid, "model": self.model, "temp": self.temp, "max_new": self.max_new, "history": self.hist, "message": text}).encode()
        req = urllib.request.Request(self.link + "/api/chat", data=body, headers={"Content-Type": "application/json"})
        full = ""
        with urllib.request.urlopen(req, timeout=120) as r:
            for line in r:
                ev = json.loads(line)
                if "t" in ev:
                    full += ev["t"]; yield full, None
                elif ev.get("done"):
                    yield full, (ev["tokens"], ev["ms"]); return
                elif ev.get("error"):
                    raise SystemExit("backend error: " + ev["error"])

    def close(self):
        pass


DONE = re.compile(r"\n\[(\d+) tokens, (\d+) ms host\]\n> $")
MARK = ["  ▟█▙ ", " ▟█▛▘ ", "▐█▘   "]           # fallback glyph art for the two-piece mark
console = Console(highlight=False)
LINK = ""
DIM, FAINT, WHITE = "grey50", "grey30", "white"


def one_line(t: str, cap: int = 1000) -> str:
    return " ".join(t.split())[:cap]


class Engine:
    def __init__(self, model: str, temp: float, max_new: int, threads: int):
        self.cmd = [ENGINE, MODELS[model], "--temp", str(temp), "--max-new", str(max_new)] + (["--threads", str(threads)] if "serve" in ENGINE else [])
        self.p = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        self._until_prompt()

    def _until_prompt(self):
        buf, dec = "", codecs.getincrementaldecoder("utf-8")("replace")
        while not buf.endswith("> "):
            c = os.read(self.p.stdout.fileno(), 4096)
            if not c:
                raise SystemExit("engine exited")
            buf += dec.decode(c)

    def feed(self, user: str, assistant: str):
        self.p.stdin.write(f"/feed {one_line(user)}\t{one_line(assistant, 2000)}\n".encode())
        self.p.stdin.flush()
        self._until_prompt()

    def ask(self, text: str):
        """Yield (full_text_so_far, None) while streaming, then (full_text, (tokens, ms))."""
        self.p.stdin.write((one_line(text) + "\n").encode())
        self.p.stdin.flush()
        dec, buf = codecs.getincrementaldecoder("utf-8")("replace"), ""
        while True:
            c = os.read(self.p.stdout.fileno(), 4096)
            if not c:
                raise SystemExit("engine exited")
            buf += dec.decode(c)
            m = DONE.search(buf)
            if m:
                yield buf[:m.start()], (int(m.group(1)), int(m.group(2)))
                return
            cut = buf.rfind("\n")
            tail = buf[cut + 1:] if cut >= 0 else None
            yield (buf[:cut] if tail is not None and (tail == "" or tail.startswith("[")) else buf), None

    def close(self):
        try:
            self.p.stdin.close(); self.p.terminate(); self.p.wait(3)
        except Exception:
            self.p.kill()


def banner(model: str):
    console.print()
    t = Text()
    t.append("▟▛ ", style=f"bold {WHITE}"); t.append("MAJOR 1", style=f"bold {WHITE}")
    console.print(t)
    console.print(Text("43M parameters · 2-bit weights · runs on a microcontroller", style=DIM))
    console.print(Text(f"model {model}   /help for commands" + (f"   backend {LINK}" if LINK else ""), style=FAINT))
    console.print(Text("─" * min(console.width, 78), style=FAINT))


HELP = [("/new", "start a new chat"), ("/model [id]", "list or switch model"), ("/temp x", "temperature 0 to 1"), ("/len n", "max tokens per reply"),
        ("/quit", "exit (or Ctrl+D)"), ("Ctrl+C", "stop a reply that is streaming")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="", help="chat with a hosted backend instead of the local engine (default: the current link in web/config.json when no local model is installed)")
    ap.add_argument("--model", default="")
    ap.add_argument("--temp", type=float, default=0.3)
    ap.add_argument("--max-new", type=int, default=120)
    ap.add_argument("--threads", type=int, default=2)
    a = ap.parse_args()
    link = (a.api or os.environ.get("MAJOR_API", "")).rstrip("/") or ("" if (ENGINE and MODELS) else current_link())
    global LINK
    LINK = link
    if link:                                                  # remote mode: the model list comes from the backend
        try:
            info = json.load(urllib.request.urlopen(link + "/api/models", timeout=15))
        except Exception as ex:                                # noqa: BLE001
            sys.exit(f"cannot reach {link}: {ex}\n(the backend may be offline, or you are not on its network)")
        MODELS.clear(); MODELS.update({m["id"]: link for m in info["models"]})
        a.model = a.model or info.get("default") or next(iter(MODELS))
    elif not (ENGINE and MODELS):
        sys.exit("no local engine/model found. Run ./install_tui.sh, or use --api <url> to chat with a hosted backend.")
    a.model = a.model or ("major-v2" if "major-v2" in MODELS else next(iter(MODELS)))
    if a.model not in MODELS:
        sys.exit(f"unknown model {a.model}; have {', '.join(MODELS)}")
    st = dict(model=a.model, temp=a.temp, max_new=a.max_new)
    hist: list[tuple[str, str]] = []

    def boot():
        e = Remote(link, st["model"], st["temp"], st["max_new"]) if link else Engine(st["model"], st["temp"], st["max_new"], a.threads)
        for u, r in hist:
            e.feed(u, r)
        return e

    with console.status(Text("loading model", style=DIM), spinner="dots", spinner_style=DIM):
        eng = boot()
    banner(st["model"])
    sess = PromptSession(history=FileHistory(os.path.join(ROOT, ".major_tui_history")))
    toolbar = HTML('<style fg="#777777">Major 1 is an AI and can make mistakes.</style>')

    while True:
        try:
            line = sess.prompt(HTML('<b>&gt;</b> '), bottom_toolbar=toolbar).strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        if line.startswith("/"):
            cmd, _, arg = line[1:].partition(" ")
            arg = arg.strip()
            if cmd in ("quit", "exit", "q"):
                break
            if cmd == "new":
                hist.clear(); eng.close(); eng = boot(); console.clear(); banner(st["model"]); continue
            if cmd == "help":
                for k, v in HELP:
                    console.print(Text.assemble((f"  {k:<14}", WHITE), (v, DIM)))
                continue
            if cmd == "model":
                if not arg:
                    for m in MODELS:
                        console.print(Text.assemble(("  ■ " if m == st["model"] else "    ", WHITE), (m, WHITE if m == st["model"] else DIM)))
                elif arg in MODELS:
                    st["model"] = arg; eng.close(); eng = boot(); console.print(Text(f"  switched to {arg} (chat context kept)", style=DIM))
                else:
                    console.print(Text(f"  unknown model: {arg}", style="red"))
                continue
            if cmd in ("temp", "len"):
                try:
                    if cmd == "temp": st["temp"] = min(max(float(arg), 0.0), 1.2)
                    else: st["max_new"] = int(min(max(int(arg), 8), 240))
                except ValueError:
                    console.print(Text("  needs a number", style="red")); continue
                eng.close(); eng = boot(); console.print(Text(f"  {cmd} = {st['temp'] if cmd == 'temp' else st['max_new']}", style=DIM)); continue
            console.print(Text(f"  unknown command /{cmd}; try /help", style="red")); continue

        console.print()
        text, stats, t0, stopped = "", None, time.time(), False
        try:
            with Live(console=console, refresh_per_second=20, transient=False) as live:
                for text, stats in eng.ask(line):
                    frame = "▚▞"[int((time.time() - t0) * 6) % 2]
                    mk = (f"{frame} " if stats is None else "▟▛ ", WHITE)
                    m = re.match(r"^\s*Thinking:\s*(.*?)(?:\s*Answer:\s*(.*))?$", text, re.S)
                    if m:                                    # visible reasoning, dim, then the answer
                        parts = [mk, ("reasoning  ", FAINT), (m.group(1).strip(), DIM)]
                        if m.group(2) is not None:
                            parts += [("\n   answer     ", FAINT), (m.group(2).strip(), WHITE)]
                        parts.append(("▌" if stats is None else "", WHITE))
                        body = Text.assemble(*parts)
                    else:
                        body = Text.assemble(mk, (text.strip() or "thinking", WHITE if text.strip() else FAINT),
                                             ("▌" if stats is None and text.strip() else "", WHITE))
                    live.update(body)
        except KeyboardInterrupt:
            stopped = True
            eng.close(); eng = boot()
            console.print(Text("  stopped", style=DIM))
        if not stopped and stats:
            reply = text.strip()
            hist.append((line, reply))
            tok, ms = stats
            console.print(Text(f"  {tok} tokens · {tok / max(ms, 1) * 1000:.0f} tok/s · {st['model']}", style=FAINT))
        console.print()
    eng.close()
    console.print(Text("bye", style=DIM))


if __name__ == "__main__":
    main()
