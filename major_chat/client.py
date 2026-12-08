"""Talking to the Major server (accounts, saved chats, streamed replies) and to a local engine."""
from __future__ import annotations

import codecs
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
import uuid

from .config import repo_root

MODEL = "major-1"


class ApiError(Exception):
    def __init__(self, msg, status=0):
        super().__init__(msg)
        self.status = status


class Api:
    def __init__(self, link: str, token: str = ""):
        self.link, self.token = link.rstrip("/"), token

    def _open(self, method, path, body=None, timeout=30):
        h = {"Content-Type": "application/json", "X-Major-Client": "tui"}
        if self.token:
            h["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(self.link + path, None if body is None else json.dumps(body).encode(), h, method=method)
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("detail", "")
            except Exception:                                # noqa: BLE001
                msg = ""
            raise ApiError(msg or f"server said {e.code}", e.code)
        except (urllib.error.URLError, OSError) as e:
            raise ApiError(f"cannot reach {self.link} ({getattr(e, 'reason', e)})")

    def call(self, method, path, body=None):
        with self._open(method, path, body) as r:
            return json.loads(r.read() or b"{}")

    def signup(self, user, pw):
        return self.call("POST", "/api/auth/signup", {"username": user, "password": pw})

    def login(self, user, pw):
        return self.call("POST", "/api/auth/login", {"username": user, "password": pw})

    def me(self):
        return self.call("GET", "/api/me")["user"]

    def logout(self):
        try:
            self.call("POST", "/api/auth/logout")
        except ApiError:
            pass

    def chats(self):
        return self.call("GET", "/api/chats")["chats"]

    def models(self):
        return self.call("GET", "/api/models")["models"]

    def save_chat(self, doc):
        return self.call("PUT", "/api/chats/" + doc["id"], doc)

    def delete_chat(self, cid):
        return self.call("DELETE", "/api/chats/" + cid)

    def stream(self, text, hist, temp, max_new, chat_id, cancel, model=MODEL):
        """Yield (text_so_far, None) while streaming, then (text, (tokens, ms))."""
        body = {"chat_id": chat_id, "model": model, "temp": temp, "max_new": max_new, "history": hist, "message": text}
        full = ""
        r = self._open("POST", "/api/chat", body, timeout=180)
        try:
            for line in r:
                if cancel.is_set():
                    return
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if "t" in ev:
                    full += ev["t"]
                    yield full, None
                elif ev.get("done"):
                    yield full, (ev["tokens"], ev["ms"])
                    return
                elif ev.get("error"):
                    raise ApiError(ev["error"])
        finally:
            r.close()


# ------------------------------------------------------------------ local engine (source checkout with a built engine and a model file)
DONE = re.compile(r"\n\[(\d+) tokens, (\d+) ms host\]\n> $")


def one_line(t, cap=1000):
    return " ".join(str(t).split())[:cap]


def local_paths():
    root = repo_root() or os.environ.get("MAJOR_HOME")
    if not root:
        return None
    eng = next((p for p in (os.path.join(root, "build", "host", n) for n in ("nd_serve", "nd_chat")) if os.path.exists(p)), None)
    mod = next((p for p in (os.path.join(root, d, "major-1.cact") for d in ("models", "")) if os.path.exists(p)), None)
    return (eng, mod) if eng and mod else None


class LocalEngine:
    """One nd_serve / nd_chat process holding the conversation; restarted with /feed when settings change or a reply is stopped."""

    def __init__(self, engine, model, temp, max_new, history):
        self.sig = (temp, max_new)
        cmd = [engine, model, "--temp", str(temp), "--max-new", str(max_new), "--calc", "1"] + (["--threads", "2"] if engine.endswith("nd_serve") else [])
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        self._until_prompt()
        for u, a in history:
            self.p.stdin.write(f"/feed {one_line(u)}\t{one_line(a, 2000)}\n".encode()); self.p.stdin.flush()
            self._until_prompt()
        self.turns = len(history)

    def _until_prompt(self):
        buf, dec = "", codecs.getincrementaldecoder("utf-8")("replace")
        while not buf.endswith("> "):
            c = os.read(self.p.stdout.fileno(), 4096)
            if not c:
                raise ApiError("local engine exited")
            buf += dec.decode(c)

    def ask(self, text, cancel):
        self.p.stdin.write((one_line(text) + "\n").encode()); self.p.stdin.flush()
        dec, buf = codecs.getincrementaldecoder("utf-8")("replace"), ""
        while True:
            c = os.read(self.p.stdout.fileno(), 4096)
            if not c:
                raise ApiError("local engine exited")
            buf += dec.decode(c)
            m = DONE.search(buf)
            if m:
                self.turns += 1
                yield buf[:m.start()], (int(m.group(1)), int(m.group(2)))
                return
            cut = buf.rfind("\n")
            tail = buf[cut + 1:] if cut >= 0 else None
            yield (buf[:cut] if tail is not None and (tail == "" or tail.startswith("[")) else buf), None
            if cancel.is_set():
                return

    def close(self):
        try:
            self.p.stdin.close(); self.p.terminate(); self.p.wait(3)
        except Exception:                                    # noqa: BLE001
            self.p.kill()


def new_chat_id():
    return "tui" + uuid.uuid4().hex[:14]
