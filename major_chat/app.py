"""The full-screen chat UI (prompt_toolkit). Layout is recomputed on every redraw, so resizing the terminal just works."""
from __future__ import annotations

import re
import textwrap
import threading
import time

from prompt_toolkit.application import Application, get_app
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.filters import Condition
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import (BufferControl, ConditionalContainer, Dimension, Float, FloatContainer, FormattedTextControl, HSplit, Layout, Window)
from prompt_toolkit.layout.menus import CompletionsMenu
from prompt_toolkit.layout.processors import BeforeInput
from prompt_toolkit.mouse_events import MouseEventType
from prompt_toolkit.styles import Style

from . import __version__
from .client import Api, ApiError, LocalEngine, new_chat_id, local_paths
from .config import save_settings
from .themes import DESCRIPTIONS, ORDER, style_dict

class ScrollText(FormattedTextControl):
    """Transcript control that scrolls with the mouse wheel / trackpad (we keep our own scroll offset)."""
    def __init__(self, *a, on_scroll=None, **k):
        super().__init__(*a, **k); self.on_scroll = on_scroll

    def mouse_handler(self, ev):
        if ev.event_type == MouseEventType.SCROLL_UP: self.on_scroll(3); return None
        if ev.event_type == MouseEventType.SCROLL_DOWN: self.on_scroll(-3); return None
        return super().mouse_handler(ev)


def _fmt_secs(s):
    return f"{s:.1f}s" if s < 10 else f"{round(s)}s"


COMMANDS = [
    ("/new", "start a new chat"), ("/resume", "open a saved chat"), ("/model", "choose the model"), ("/mouse", "wheel scrolling on or off (off = select text freely)"), ("/theme", "choose a colour theme"), ("/temp", "temperature: steadier or more varied"),
    ("/length", "maximum reply length"), ("/whoami", "show who you are signed in as"), ("/logout", "sign out and exit"), ("/help", "show commands and keys"),
    ("/quit", "exit"),
]
MARK = "▟▛"
THINK = re.compile(r"^\s*Thinking:\s*(.*?)(?:\s*\bAnswer:\s*(.*))?$", re.S)


class SlashCompleter(Completer):
    def get_completions(self, document, complete_event):
        t = document.text_before_cursor
        if not t.startswith("/") or " " in t:
            return
        for name, desc in COMMANDS:
            if name.startswith(t.lower()):
                yield Completion(name, start_position=-len(t), display=name, display_meta=desc)


class Selector:
    """A centred list you move through with the arrow keys. Enter picks, Esc cancels."""

    def __init__(self):
        self.title, self.items, self.index, self.cb, self.open = "", [], 0, None, False

    def show(self, title, items, current, cb):
        """items: [(label, value, description)]"""
        self.title, self.items, self.cb, self.open = title, items, cb, True
        self.index = next((i for i, it in enumerate(items) if it[1] == current), 0)

    def fragments(self):
        try:
            cols = get_app().output.get_size().columns
        except Exception:                                             # noqa: BLE001
            cols = 100
        lw = max([len(i[0]) for i in self.items] + [4]) + 2                          # name column, then the description
        w = max([len(self.title) + 2, 34] + [5 + lw + len(i[2]) + 1 for i in self.items])
        w = max(24, min(w, cols - 4))
        out = [("class:menu.title", " " + self.title.ljust(w - 1) + "\n")]
        for i, (label, value, desc) in enumerate(self.items):
            sel = i == self.index
            room = max(0, w - 4 - lw - 1)
            d = desc if len(desc) <= room else (desc[:max(0, room - 1)] + "…" if room > 1 else "")
            row = f" {'›' if sel else ' '} {label.ljust(lw)}{d}"
            out.append(("class:menu.sel" if sel else "class:menu", row.ljust(w) + "\n"))
        out.append(("class:menu.dim", " ↑↓ choose · enter select · esc cancel".ljust(w) + "\n"))
        return out[:-1] + [(out[-1][0], out[-1][1].rstrip("\n"))]


class ChatApp:
    def __init__(self, api: Api | None, user: str, settings: dict, backend: str = "hosted", models=None):
        self.api, self.user, self.s = api, user, settings
        self.models = models or [{"id": "major-1", "label": "Major 1 Flash", "desc": "Quick, friendly chat and simple sums. Runs on a microcontroller."}]
        self.model_id = self.models[0]["id"]
        self.msgs: list[dict] = []                       # {role, text, meta}
        self.chat_id, self.created = new_chat_id(), int(time.time() * 1000)
        self.busy, self.cancel, self.err = False, threading.Event(), ""
        self.off = 0                                     # lines scrolled up from the bottom
        self.engine: LocalEngine | None = None
        self.local = local_paths() if backend == "local" else None
        self.selector = Selector()
        self.notice, self.notice_t = "", 0.0
        self.last_h = 20
        self.quit_armed = 0.0
        self.buf = Buffer(completer=SlashCompleter(), complete_while_typing=True, accept_handler=self._accept, multiline=False)
        self.app = self._build()

    # ------------------------------------------------------------- helpers
    def say(self, text, secs=4):
        self.notice, self.notice_t = text, time.time() + secs
        self.app.invalidate()

    def hist(self):
        return [[m["u"], m["a"]] for m in self.pairs()]

    def pairs(self):
        out, u = [], None
        for m in self.msgs:
            if m["role"] == "user":
                u = m["text"]
            elif u is not None and not m.get("partial"):
                out.append({"u": u, "a": m["text"], "think": m.get("secs")}); u = None
        return out

    # ------------------------------------------------------------- transcript
    def transcript_lines(self, width):
        W = max(20, width - 4)
        lines = []

        def add(frags):
            lines.append(frags)

        for i, m in enumerate(self.msgs):
            if m["role"] == "user":
                for j, ln in enumerate(self._wrap(m["text"], W - 2)):
                    add([("class:user", "› " if j == 0 else "  "), ("", ln)])
                add([])
            else:
                t = m["text"].strip()
                mt = THINK.match(t) if t.startswith("Thinking:") else None
                first = True
                glyph = (MARK + " ") if not m.get("partial") else ("▚▞"[int(time.time() * 6) % 2] + "  ")
                if m.get("partial") and not t:
                    add([("class:accent", glyph), ("class:dim", "thinking")]); continue
                if mt:
                    open_ = self._think_open(m, mt)
                    live = m.get("partial") and mt.group(2) is None
                    label = "Thinking…" if live else (f"Thought for {_fmt_secs(m['secs'])}" if m.get("secs") is not None else "Thought")
                    add([("class:accent", glyph), ("class:reasonbar", "│ "), ("class:reason", ("▾ " if open_ else "▸ ") + label, self._toggle_handler(m))]); first = False
                    if open_:
                        for ln in self._wrap(mt.group(1), W - 6):
                            add([("class:accent", glyph if first else "   "), ("class:reasonbar", "│ "), ("class:reason", ln)]); first = False
                    if mt.group(2) is not None:
                        for ln in self._wrap(mt.group(2), W - 3):
                            add([("class:accent", glyph if first else "   "), ("class:bot", ln)]); first = False
                else:
                    for ln in self._wrap(t, W - 3):
                        add([("class:accent", glyph if first else "   "), ("class:bot", ln)]); first = False
                if m.get("partial"):
                    lines[-1] = lines[-1] + [("class:accent", "▌")]
                elif m.get("meta"):
                    add([("", "   "), ("class:faint", m["meta"])])
                elif m.get("err"):
                    add([("", "   "), ("class:err", m["err"])])
                add([])
        return lines

    def _think_open(self, m, mt):
        """Open while the model is still thinking; folded once the answer starts; a click or ctrl+t overrides both."""
        if m.get("open") is not None:
            return m["open"]
        return bool(m.get("partial")) and mt.group(2) is None

    def _toggle_handler(self, m):
        def handler(ev):
            if ev.event_type == MouseEventType.MOUSE_UP:
                mt = THINK.match(m["text"].strip()) if m["text"].strip().startswith("Thinking:") else None
                m["open"] = not (self._think_open(m, mt) if mt else False)
                get_app().invalidate()
                return None
            return NotImplemented
        return handler

    def toggle_thinking(self):
        """ctrl+t: fold or unfold every thinking block."""
        blocks = [(m, THINK.match(m["text"].strip())) for m in self.msgs if m["role"] == "assistant" and m["text"].strip().startswith("Thinking:")]
        any_open = any(self._think_open(m, mt) for m, mt in blocks if mt)
        for m, _ in blocks:
            m["open"] = not any_open
        self.app.invalidate()

    @staticmethod
    def _wrap(text, width):
        out = []
        for para in text.split("\n") or [""]:
            out += textwrap.wrap(para, width, break_long_words=True, replace_whitespace=False) or [""]
        return out

    def transcript_fragments(self):
        size = get_app().output.get_size(); cols = size.columns
        h = max(3, self.last_h)
        lines = self.transcript_lines(cols)
        if not lines:
            return self.empty_screen(cols, h)
        self.max_off = max(0, len(lines) - h)
        self.off = min(max(0, self.off), self.max_off)
        end = len(lines) - self.off
        view = lines[max(0, end - h):end]
        out = []
        for ln in view:
            out.append(("", "  "))
            out.extend(ln)
            out.append(("", "\n"))
        if self.off:
            out.append(("class:faint", f"  ↓ {self.off} more lines below (End to jump)"))
        elif out:
            out.pop()                                     # trailing newline
        return FormattedText(out)

    def empty_screen(self, cols, h):
        pad = max(0, (h - 8) // 2)
        c = lambda s: max(0, (cols - len(s)) // 2)
        rows = [[]] * pad
        rows += [[("", " " * c("▟▛  M A J O R")), ("class:accent", "▟▛  M A J O R")], [],
                 [("", " " * c("How can I help?")), ("", "How can I help?")], [],
                 [("", " " * c("type / for commands")), ("class:faint", "type / for commands")]]
        out = []
        for r in rows:
            out.extend(r); out.append(("", "\n"))
        return FormattedText(out[:-1])

    # ------------------------------------------------------------- chrome
    def header(self):
        cols = get_app().output.get_size().columns
        mid = f"   {self.model_id}  ·  {self.s['theme']}"
        left = [("class:accent", f" {MARK} MAJOR"), ("class:faint", mid)]
        right = f"{self.user}  " if self.user else ""
        pad = max(1, cols - len(" ▟▛ MAJOR") - len(mid) - len(right))
        return FormattedText(left + [("", " " * pad), ("class:dim", right)])

    def status(self):
        if self.notice and time.time() < self.notice_t:
            return FormattedText([("class:accent", " " + self.notice)])
        if self.busy:
            return FormattedText([("class:dim", " generating · ctrl+c to stop")])
        cols = get_app().output.get_size().columns
        full = " Major is an AI and can make mistakes · / commands · ↑↓ scroll · ctrl+p/n earlier prompts"
        return FormattedText([("class:faint", full if cols >= len(full) + 2 else " / commands · ↑↓ scroll · ctrl+c stop" if cols >= 42 else " / commands")])

    def rule(self):
        cols = get_app().output.get_size().columns
        return FormattedText([("class:hr", "─" * cols)])

    # ------------------------------------------------------------- input handling
    def _accept(self, buf):
        text = buf.text.strip()
        buf.reset()
        if not text:
            return True
        if text.startswith("/"):
            self.command(text)
        elif self.busy:
            self.say("Wait for the reply to finish, or press ctrl+c to stop it.")
        else:
            self.send(text)
        return True

    def command(self, text):
        cmd, _, arg = text[1:].partition(" ")
        cmd = cmd.lower()
        if cmd in ("quit", "exit", "q"):
            self.app.exit()
        elif cmd == "new":
            self.new_chat()
        elif cmd == "help":
            self.help()
        elif cmd == "model":
            self.selector.show("Model", [(m.get("label") or m["id"], m["id"], m.get("desc", "")) for m in self.models], self.model_id, self.set_model)
        elif cmd == "mouse":
            self.s["mouse"] = not self.s.get("mouse", True); save_settings(self.s)
            self.say("mouse wheel scrolling on (hold shift or option to select text)" if self.s["mouse"] else "mouse wheel scrolling off")
        elif cmd == "theme":
            self.selector.show("Theme", [(n, n, DESCRIPTIONS[n]) for n in ORDER], self.s["theme"], self.set_theme)
        elif cmd == "temp":
            opts = [(f"{v:.1f}", v, d) for v, d in ((0.0, "most predictable"), (0.1, ""), (0.2, ""), (0.3, "default"), (0.5, "a little varied"), (0.7, "varied"), (1.0, "wild"))]
            self.selector.show("Temperature", opts, self.s["temp"], self.set_temp)
        elif cmd == "length":
            opts = [(str(v), v, d) for v, d in ((60, "short"), (120, ""), (180, ""), (256, "default"), (320, "longest"))]
            self.selector.show("Reply length (tokens)", opts, self.s["max_new"], self.set_len)
        elif cmd == "resume":
            self.resume()
        elif cmd == "whoami":
            self.say(f"signed in as {self.user}" if self.user else "not signed in")
        elif cmd == "logout":
            from .config import clear_auth
            if self.api:
                self.api.logout()
            clear_auth(); self.app.exit(result="logout")
        else:
            self.say(f"unknown command /{cmd} · type / to see the list")

    def help(self):
        rows = [f"  {n:<9} {d}" for n, d in COMMANDS] + ["", "  wheel, ↑ ↓ pgup pgdn   scroll the chat      home / end   top / bottom", "  click \"Thought for…\" or ctrl+t   fold / unfold thinking", "  ctrl+p / ctrl+n   earlier prompts      ctrl+c   stop a reply",
                                                          "  ctrl+d   quit            tab   complete a command"]
        self.msgs.append({"role": "assistant", "text": "Commands\n" + "\n".join(rows), "meta": ""})
        self.off = 0

    def set_model(self, mid):
        if mid != self.model_id:
            self.model_id = mid; self._drop_engine()
        self.say(f"model: {mid}")

    def set_theme(self, name):
        self.s["theme"] = name; save_settings(self.s)
        self.app.style = Style.from_dict(style_dict(name)); self.say(f"theme: {name}")

    def set_temp(self, v):
        self.s["temp"] = v; save_settings(self.s); self.say(f"temperature {v:.1f}")

    def set_len(self, v):
        self.s["max_new"] = v; save_settings(self.s); self.say(f"reply length {v}")

    def new_chat(self):
        self.stop()
        self.msgs.clear(); self.chat_id, self.created, self.off = new_chat_id(), int(time.time() * 1000), 0
        self._drop_engine(); self.say("new chat")

    def resume(self):
        if not self.api:
            return self.say("saved chats need an account")
        try:
            chats = self.api.chats()
        except ApiError as e:
            return self.say(str(e))
        if not chats:
            return self.say("no saved chats yet")
        items = [((c.get("title") or "untitled")[:44], c, f"{len(c.get('turns', []))} turns") for c in chats[:30]]
        self.selector.show("Saved chats", items, None, self.load_chat)

    def load_chat(self, c):
        self.stop(); self._drop_engine()
        self.chat_id, self.created, self.off = c["id"], c.get("created") or int(time.time() * 1000), 0
        self.msgs = []
        for t in c.get("turns", []):
            self.msgs.append({"role": "user", "text": t["u"]})
            meta = t.get("meta") or {}
            self.msgs.append({"role": "assistant", "text": t["a"], "meta": f"{meta['tokens']} tokens" if meta.get("tokens") else "", "secs": meta.get("think")})
        self.say("chat loaded")

    # ------------------------------------------------------------- generation
    def stop(self):
        if self.busy:
            self.cancel.set()

    def _drop_engine(self):
        if self.engine:
            self.engine.close(); self.engine = None

    def send(self, text):
        self.err = ""
        hist = self.hist()
        self.msgs.append({"role": "user", "text": text})
        self.msgs.append({"role": "assistant", "text": "", "partial": True})
        self.busy, self.off = True, 0
        self.cancel = threading.Event()
        threading.Thread(target=self._run, args=(text, hist, self.cancel), daemon=True).start()
        self.app.invalidate()

    def _run(self, text, hist, cancel):
        m = self.msgs[-1]
        stats, full, stopped = None, "", False
        try:
            if self.local:
                eng, mod = self.local
                if not self.engine or self.engine.sig != (self.s["temp"], self.s["max_new"]) or self.engine.turns != len(hist):
                    self._drop_engine(); self.engine = LocalEngine(eng, mod, self.s["temp"], self.s["max_new"], hist)
                gen = self.engine.ask(text, cancel)
            else:
                gen = self.api.stream(text, hist, self.s["temp"], self.s["max_new"], self.chat_id, cancel, self.model_id)
            for full, stats in gen:
                m["text"] = full
                if full.lstrip().startswith("Thinking:"):
                    m.setdefault("t0", time.time())
                    if "secs" not in m and "Answer:" in full:
                        m["secs"] = time.time() - m["t0"]
                self.app.invalidate()
                if cancel.is_set():
                    stopped = True
                    break
        except ApiError as e:
            m["err"] = str(e) + ("  (type /logout to sign in again)" if e.status == 401 else "")
        except Exception as e:                               # noqa: BLE001
            m["err"] = f"error: {e}"
        m["partial"] = False
        if "t0" in m and "secs" not in m:
            m["secs"] = time.time() - m["t0"]
        if stopped:
            self._drop_engine()                              # the engine cannot be interrupted: rebuild it from the saved turns next time
            m["text"] = (full.strip() + "  (stopped)") if full.strip() else "(stopped)"
            m["partial"] = False
            self.msgs.pop(-2) if False else None
        elif stats:
            tok, ms = stats
            m["meta"] = f"{tok} tokens · {tok / max(ms, 1) * 1000:.0f} tok/s"
            self.save_remote()
        elif not m.get("text") and not m.get("err"):
            m["err"] = "(no reply)"
        self.busy = False
        self.app.invalidate()

    def save_remote(self):
        if not self.api or not self.user:
            return
        pairs = self.pairs()
        if not pairs:
            return
        turns = [{"u": p["u"], "a": p["a"], "meta": ({"think": round(p["think"], 1)} if p.get("think") is not None else {})} for p in pairs]
        title = pairs[0]["u"][:60]
        try:
            self.api.save_chat({"id": self.chat_id, "title": title, "model": "major-1", "created": self.created, "updated": int(time.time() * 1000), "turns": turns})
        except ApiError:
            pass                                             # saving is best effort; the chat itself still works

    # ------------------------------------------------------------- build
    def _build(self):
        kb = KeyBindings()
        sel_open = Condition(lambda: self.selector.open)
        has_comp = Condition(lambda: self.buf.complete_state is not None and bool(self.buf.complete_state.completions) and not self.selector.open)
        plain = ~sel_open & ~has_comp

        @kb.add("up", filter=sel_open, eager=True)
        def _(e): self.selector.index = (self.selector.index - 1) % len(self.selector.items)

        @kb.add("down", filter=sel_open, eager=True)
        def _(e): self.selector.index = (self.selector.index + 1) % len(self.selector.items)

        @kb.add("enter", filter=sel_open, eager=True)
        def _(e):
            it = self.selector.items[self.selector.index]; cb = self.selector.cb
            self.selector.open = False
            if cb:
                cb(it[1])

        @kb.add("escape", filter=sel_open, eager=True)
        @kb.add("q", filter=sel_open, eager=True)
        def _(e): self.selector.open = False

        @kb.add("up", filter=has_comp, eager=True)
        def _(e): self.buf.complete_previous()

        @kb.add("down", filter=has_comp, eager=True)
        def _(e): self.buf.complete_next()

        @kb.add("enter", filter=has_comp, eager=True)
        def _(e):
            st = self.buf.complete_state
            c = st.current_completion or st.completions[0]
            self.buf.cancel_completion() if st.current_completion else None
            self.buf.text = c.text
            self.buf.validate_and_handle()

        @kb.add("tab", filter=has_comp, eager=True)
        def _(e):
            st = self.buf.complete_state
            self.buf.apply_completion(st.current_completion or st.completions[0])

        @kb.add("escape", filter=has_comp, eager=True)
        def _(e): self.buf.cancel_completion(); self.buf.reset()

        def scroll(n):
            self.off = max(0, self.off + n)

        @kb.add("up", filter=plain, eager=True)
        def _(e): scroll(1)

        @kb.add("down", filter=plain, eager=True)
        def _(e): scroll(-1)

        @kb.add("pageup", filter=~sel_open, eager=True)
        def _(e): scroll(max(3, self.last_h - 2))

        @kb.add("pagedown", filter=~sel_open, eager=True)
        def _(e): scroll(-max(3, self.last_h - 2))

        @kb.add("home", filter=plain & Condition(lambda: not self.buf.text), eager=True)
        def _(e): self.off = 10 ** 6

        @kb.add("end", filter=plain & Condition(lambda: not self.buf.text), eager=True)
        def _(e): self.off = 0

        @kb.add("c-t", filter=~sel_open)
        def _(e): self.toggle_thinking()

        @kb.add("c-p", filter=~sel_open)
        def _(e): self.buf.history_backward()

        @kb.add("c-n", filter=~sel_open)
        def _(e): self.buf.history_forward()

        @kb.add("c-c", eager=True)
        def _(e):
            if self.selector.open:
                self.selector.open = False
            elif self.busy:
                self.stop(); self.say("stopped")
            elif self.buf.text:
                self.buf.reset()
            elif time.time() - self.quit_armed < 2:
                e.app.exit()
            else:
                self.quit_armed = time.time(); self.say("press ctrl+c again (or ctrl+d) to quit")

        @kb.add("c-d", eager=True)
        def _(e): e.app.exit()

        transcript = Window(ScrollText(self.transcript_fragments, focusable=False, on_scroll=scroll), wrap_lines=False, always_hide_cursor=True, style="class:root")
        self.transcript = transcript
        inp = Window(BufferControl(self.buf, input_processors=[BeforeInput([("class:accent", "› ")])]), height=Dimension(min=1, max=1), wrap_lines=False, style="class:root")
        selw = ConditionalContainer(Window(FormattedTextControl(self.selector.fragments), width=Dimension(min=34, max=110), height=Dimension(min=3), style="class:menu"), filter=Condition(lambda: self.selector.open))
        body = HSplit([
            Window(FormattedTextControl(self.header), height=1, style="class:root"),
            transcript,
            Window(FormattedTextControl(self.rule), height=1, style="class:root"),
            inp,
            Window(FormattedTextControl(self.rule), height=1, style="class:root"),
            Window(FormattedTextControl(self.status), height=1, style="class:root"),
        ], style="class:root")
        root = FloatContainer(body, style="class:root", floats=[
            Float(xcursor=True, ycursor=True, content=CompletionsMenu(max_height=9, scroll_offset=1), transparent=False),
            Float(content=selw),
        ])
        app = Application(layout=Layout(root, focused_element=inp), key_bindings=kb, style=Style.from_dict(style_dict(self.s["theme"])), full_screen=True,
                          refresh_interval=0.12, mouse_support=Condition(lambda: self.s.get("mouse", True)), erase_when_done=True)

        def after_render(_):
            ri = transcript.render_info
            if ri and ri.window_height != self.last_h:
                self.last_h = ri.window_height
                app.invalidate()
        app.after_render += after_render
        return app

    def run(self):
        try:
            return self.app.run()
        finally:
            self._drop_engine()
