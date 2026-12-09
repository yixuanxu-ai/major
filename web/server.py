"""major web server: static front end + a streaming chat API on top of the C engine.

The UI is plain HTML/CSS/JS in this folder (no build step). This file only:
  GET  /               landing page          GET /chat/   the chat app
  GET  /api/models     models available on disk
  POST /api/v1/chat/completions   OpenAI-compatible chat (stateless; stream or not), GET /api/v1/models; docs at /api/ ; whitepaper at /paper/
  GET  /api/health     engine info
  POST /api/chat       stream one reply as NDJSON lines: {"t": "text"} ... {"done": true, "tokens": n, "ms": m}

Engine: build/host/nd_serve (the ESP32 engine built for this CPU, row-parallel GEMV), one process per chat, restored
from the client's history with /feed (exact context). Run:  python web/server.py   (127.0.0.1:8088)
All URLs in the page are relative, so it works behind `tailscale serve --set-path /major`, which strips the prefix.
"""
from __future__ import annotations

import asyncio
import codecs
import json
import os
import re
import time

import uvicorn
import accounts
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_serve, _chat = (os.path.join(os.environ.get("MAJOR_BUILD") or os.path.join(ROOT, "build", "host"), n) for n in ("nd_serve", "nd_chat"))
ENGINE = os.environ.get("MAJOR_ENGINE", _serve if os.path.exists(_serve) else _chat)
THREADS = int(os.environ.get("MAJOR_THREADS", "2"))          # = physical cores on this machine
PORT = int(os.environ.get("MAJOR_PORT", "8088"))
MAX_ENGINES = int(os.environ.get("MAJOR_MAX_SESSIONS", "8"))
IDLE_SECONDS = int(os.environ.get("MAJOR_IDLE_SECONDS", "1200"))
MAX_QUEUE = 4

MODEL_INFO = {  # id -> (file, label, description). Public models.
    "major-1": ("major-1.cact", "Major 1 Flash", "Quick, friendly chat and simple sums. Runs on a microcontroller."),
    # server only (too much memory for the chip: its cache is 1,024 tokens); the file is never in the public repo
    # experimental build, only for the accounts listed in RESTRICTED (it refuses a few ordinary requests: see EXPERIMENTS E16)
    "king-1-exp": ("king-1-exp.cact", "King 1 Exp", "Experimental: fixes shouted greetings and 'can you code?', but may refuse some ordinary requests. Invite only."),
    "major-1-think": ("major-1-think.cact", "Major 1 Think", "Plans before it answers, and can do a bit of math."),
    "major-1-exp": ("major-1-exp.cact", "Major 1 Exp", "New test build: more facts, and a built-in calculator for sums. May change at any time."),
    "major-1-think-exp": ("major-1-think-exp.cact", "Major 1 Think Exp", "New test build: plans first, and uses a built-in calculator for sums. May change at any time."),
    "king-1-preview": ("king-1-preview.cact", "King 1 Preview", "Remembers much longer conversations. Preview, server only."),
}
PLANNED = {"major-1-think", "major-1-think-exp"}                      # models that write "Thinking: ... Answer: ..."; earlier plans are kept out of their context (recall)
CALC = {"major-1", "major-1-think", "major-1-think-exp", "major-1-exp"}                                          # models trained to write sums for the calculator (engine/include/nd_calc.h); it stays off for the others
_PLAN = re.compile(r"^\s*Thinking:.*?\bAnswer:\s*(.*)$", re.S)


LOOP = re.compile(r"(.{1,12}?)\1{11,}$", re.S)     # the same 1-12 characters at least 12 times in a row: the model is stuck
UNREADABLE = "I couldn't read that one. Could you type it again?"


def missing_answer(model: str, text: str) -> str:
    """What to append when a planning model stopped inside its plan (stuck, or out of tokens), so the user always gets a reply."""
    return "\nAnswer: " + UNREADABLE if model in PLANNED and text.lstrip().startswith("Thinking:") and "Answer:" not in text else ""


def strip_plan(text: str) -> str:
    m = _PLAN.match(text or "")
    return m.group(1).strip() if m else text


RESTRICTED = {"king-1-exp": {"yixuan"}, "major-1-exp": {"yixuan"}, "major-1-think-exp": {"yixuan"}}                                       # model id -> usernames (lowercase) allowed to see and use it
ACCOUNT_ONLY = {"major-1-think"}                                              # any signed-in account; guests see it greyed out and cannot use it
ALIASES = {"major-1-king-preview": "king-1-preview"}                        # the preview's first name
LEGACY_IDS = {"major-v1", "major-v2", "major-v3", "major-v4", "major"}      # older ids (saved chats, old clients) all mean major-1


def _find(name):                                    # models/ in the repo, or the repo root
    for d in ("models", ""):
        p = os.path.join(ROOT, d, name)
        if os.path.exists(p):
            return p
    return None


MODELS = {k: _find(v[0]) for k, v in MODEL_INFO.items() if _find(v[0])}
DEFAULT_MODEL = next((k for k in MODELS if k not in RESTRICTED and k not in ACCOUNT_ONLY), "")


def can_use(model: str, request) -> bool:
    """Public models are open to everyone; restricted ones only to the listed signed-in accounts."""
    allow = RESTRICTED.get(model)
    if allow is None and model not in ACCOUNT_ONLY:
        return True
    u = accounts.user_for(_bearer(request)) if request is not None else None
    return bool(u) and (allow is None or u[1].lower() in allow)


def resolve_model(m):
    m = ALIASES.get(m, m)
    return DEFAULT_MODEL if (not m or m in LEGACY_IDS) else m


CHAT_ID = re.compile(r"^[A-Za-z0-9_-]{6,48}$")
DONE = re.compile(r"\n\[(\d+) tokens, (\d+) ms host\]\n> $")


def one_line(text, cap=1000) -> str:
    return " ".join(str(text).split())[:cap]


class Engine:
    """One nd_serve process: restore history with /feed, then stream replies."""

    def __init__(self, model: str, temp: float, max_new: int):
        self.sig = (model, temp, max_new)
        self.turns = 0                          # exchanges loaded into the context so far
        self.hist = []                          # their text: an edited reply must not be answered from the old context
        self.proc: asyncio.subprocess.Process | None = None
        self.last_used = time.time()

    async def start(self):
        model, temp, max_new = self.sig
        self.proc = await asyncio.create_subprocess_exec(
            ENGINE, MODELS[model], "--temp", str(temp), "--max-new", str(max_new), "--calc", "1" if model in CALC else "0", "--threads", str(THREADS),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        await self._until_prompt()

    async def _until_prompt(self):
        buf, dec = "", codecs.getincrementaldecoder("utf-8")("replace")
        while not buf.endswith("> "):
            chunk = await self.proc.stdout.read(4096)
            if not chunk:
                raise RuntimeError("engine exited")
            buf += dec.decode(chunk)

    async def feed(self, user: str, assistant: str):
        self.hist.append((one_line(user), one_line(assistant, 2000)))
        if self.sig[0] in PLANNED:
            assistant = strip_plan(assistant)              # history holds the answers only, as in training
        self.proc.stdin.write(f"/feed {one_line(user)}\t{one_line(assistant, 2000)}\n".encode())
        await self.proc.stdin.drain()
        await self._until_prompt()
        self.turns += 1

    async def ask(self, text: str):
        """Yield (delta_text, final_stats|None); final_stats = (tokens, ms) on the last item."""
        self.last_used = time.time()
        self.proc.stdin.write((one_line(text) + "\n").encode())
        await self.proc.stdin.drain()
        dec, buf, sent = codecs.getincrementaldecoder("utf-8")("replace"), "", 0
        while True:
            chunk = await self.proc.stdout.read(4096)
            if not chunk:
                raise RuntimeError("engine exited")
            buf += dec.decode(chunk)
            m = DONE.search(buf)
            if m:
                full = buf[:m.start()]
                yield full[sent:], (int(m.group(1)), int(m.group(2)))
                self.turns += 1
                self.hist.append((one_line(text), one_line(full, 2000)))
                self.last_used = time.time()
                return
            cut = buf.rfind("\n")                # hold back a possible footer start
            tail = buf[cut + 1:] if cut >= 0 else None
            safe = buf[:cut] if tail is not None and (tail == "" or tail.startswith("[")) else buf
            if len(safe) > sent:
                yield safe[sent:], None
                sent = len(safe)

    async def stop(self):
        if self.proc and self.proc.returncode is None:
            try:
                self.proc.stdin.close()
                self.proc.terminate()
                await asyncio.wait_for(self.proc.wait(), 3)
            except Exception:                    # noqa: BLE001
                self.proc.kill()


ENGINES: dict[str, Engine] = {}
GEN = asyncio.Semaphore(1)                       # one generation at a time = full speed for whoever is talking
WAITING = 0


async def drop(chat_id: str):
    e = ENGINES.pop(chat_id, None)
    if e:
        await e.stop()


async def reaper():
    while True:
        await asyncio.sleep(60)
        for k, e in list(ENGINES.items()):
            if time.time() - e.last_used > IDLE_SECONDS:
                await drop(k)


app = FastAPI(title="major", docs_url=None, redoc_url=None, openapi_url=None)
# The static site on GitHub Pages queries this server ("the current link"), so allow its origin. Override with MAJOR_CORS="https://a,https://b".
CORS = [o for o in os.environ.get("MAJOR_CORS", "https://yixuanxu-ai.github.io,http://localhost:8088,http://127.0.0.1:8088").split(",") if o]
app.add_middleware(CORSMiddleware, allow_origins=CORS, allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"], allow_headers=["*"], allow_private_network=True, max_age=600)   # PNA: a public page (Pages) calling a tailnet address


@app.on_event("startup")
async def _startup():
    asyncio.create_task(reaper())


@app.on_event("shutdown")
async def _shutdown():
    await asyncio.gather(*[e.stop() for e in list(ENGINES.values())])


# ---------------------------------------------------------------- accounts and saved chats
def _bearer(request: Request) -> str:
    h = request.headers.get("authorization", "")
    return h[7:].strip() if h.lower().startswith("bearer ") else ""


def _need_user(request: Request):
    u = accounts.user_for(_bearer(request))
    if not u:
        raise HTTPException(401, "sign in required")
    return u


def _auth(fn, *a):
    try:
        return fn(*a)
    except accounts.AuthError as e:
        raise HTTPException(e.status, str(e))



# ---- abuse limits (the server may be reachable from the whole internet)
from collections import deque
_HITS: dict = {}
LIMITS = {"chat": [(60, 20), (3600, 300)], "signup": [(3600, 5)], "login": [(60, 10)]}   # (window seconds, max requests) per visitor
SIGNUPS_PER_DAY = int(os.environ.get("MAJOR_SIGNUPS_PER_DAY", "200"))
MAX_BODY = 64 * 1024


def visitor(request: Request) -> str:
    """The visitor's address. Behind the local reverse proxy every connection comes from loopback, so trust X-Forwarded-For only then."""
    host = request.client.host if request.client else ""
    if host in ("127.0.0.1", "::1"):
        fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if fwd:
            return fwd[:64]
    return host


def limited(request: Request, kind: str) -> None:
    now, ip = time.time(), visitor(request)
    for window, cap in LIMITS[kind]:
        q = _HITS.setdefault((kind, window, ip), deque())
        while q and q[0] < now - window:
            q.popleft()
        if len(q) >= cap:
            raise HTTPException(429, "too many requests, slow down", headers={"Retry-After": str(int(q[0] + window - now) + 1)})
        q.append(now)
    if len(_HITS) > 20000:                       # forget idle visitors
        for k in [k for k, q in _HITS.items() if not q or q[-1] < now - k[1]]:
            _HITS.pop(k, None)


_SIGNUPS: deque = deque()


def signups_open() -> bool:
    now = time.time()
    while _SIGNUPS and _SIGNUPS[0] < now - 86400:
        _SIGNUPS.popleft()
    return len(_SIGNUPS) < SIGNUPS_PER_DAY


@app.middleware("http")
async def cap_body(request: Request, call_next):
    try:
        if int(request.headers.get("content-length", "0")) > MAX_BODY:
            return JSONResponse({"detail": "request too large"}, status_code=413)
    except ValueError:
        return JSONResponse({"detail": "bad request"}, status_code=400)
    return await call_next(request)


@app.post("/api/auth/signup")
async def auth_signup(request: Request):
    limited(request, "signup")
    if not signups_open():
        raise HTTPException(429, "new sign-ups are paused for today; try again tomorrow")
    b = await request.json()
    addr = visitor(request)
    _SIGNUPS.append(time.time())
    return _auth(accounts.signup, b.get("username"), b.get("password"), addr, request.headers.get("x-major-client", "web"))


@app.post("/api/auth/login")
async def auth_login(request: Request):
    limited(request, "login")
    b = await request.json()
    addr = visitor(request)
    return _auth(accounts.login, b.get("username"), b.get("password"), addr, request.headers.get("x-major-client", "web"))


@app.post("/api/auth/logout")
async def auth_logout(request: Request):
    tok = _bearer(request)
    if tok:
        accounts.logout(tok)
    return {"ok": True}


@app.get("/api/me")
async def me(request: Request):
    uid, name = _need_user(request)
    return {"user": name, "avatar": accounts.get_avatar(uid)}


@app.put("/api/me")
async def me_put(request: Request):
    uid, name = _need_user(request)
    return {"user": name, "avatar": _auth(accounts.set_avatar, uid, (await request.json()).get("avatar"))}


@app.get("/api/chats")
async def chats_list(request: Request):
    uid, _ = _need_user(request)
    return {"chats": accounts.list_chats(uid)}


@app.put("/api/chats/{chat_id}")
async def chats_put(chat_id: str, request: Request):
    uid, _ = _need_user(request)
    return _auth(accounts.save_chat, uid, chat_id, await request.json())


@app.delete("/api/chats/{chat_id}")
async def chats_delete(chat_id: str, request: Request):
    uid, _ = _need_user(request)
    accounts.delete_chat(uid, chat_id)
    return {"ok": True}


@app.delete("/api/chats")
async def chats_delete_all(request: Request):
    uid, _ = _need_user(request)
    accounts.delete_chat(uid, None)
    return {"ok": True}


@app.get("/api/models")
async def models(request: Request):
    info = lambda k: {"id": k, "label": MODEL_INFO.get(k, ("", k, ""))[1], "desc": MODEL_INFO.get(k, ("", k, ""))[2]}
    return {"default": DEFAULT_MODEL, "models": [info(k) for k in MODELS if can_use(k, request)],
            "locked": [info(k) for k in MODELS if k in ACCOUNT_ONLY and not can_use(k, request)]}     # shown greyed out to guests; a separate list so other clients never offer them


@app.get("/api/health")
async def health():
    return {"ok": bool(MODELS), "engine": os.path.basename(ENGINE), "threads": THREADS, "chats": len(ENGINES)}


def _clean_history(raw):
    out = []
    for t in (raw or [])[-40:]:
        if isinstance(t, (list, tuple)) and len(t) >= 2 and isinstance(t[0], str) and isinstance(t[1], str):
            out.append((one_line(t[0]), one_line(t[1], 2000)))
    return out


async def generate(chat_id, model, message, history, temp, max_new):
    """Yield events: {"queued"}, {"start","restored"}, {"t": delta}, {"done","tokens","ms"}, {"error"}. One generation at a time."""
    global WAITING
    released = False
    WAITING += 1
    try:
        if GEN.locked():
            yield {"queued": True}
        async with GEN:
            WAITING -= 1
            released = True
            try:
                sig = (model, temp, max_new)
                e = ENGINES.get(chat_id)
                if not (e and model not in PLANNED and e.sig == sig and e.turns == len(history) and e.proc and e.proc.returncode is None
                        and e.hist == [(one_line(u), one_line(a, 2000)) for u, a in history]):
                    await drop(chat_id)
                    while len(ENGINES) >= MAX_ENGINES:
                        await drop(min(ENGINES, key=lambda k: ENGINES[k].last_used))
                    e = Engine(*sig)
                    await e.start()
                    for u, a in history:     # restore the exact context
                        await e.feed(u, a)
                    ENGINES[chat_id] = e
                yield {"start": True, "restored": len(history)}
                text, pieces, t0, gen = "", 0, time.time(), e.ask(message)
                async for delta, stats in gen:
                    if delta:
                        text += delta
                        pieces += 1
                        yield {"t": delta}
                    stuck = not stats and LOOP.search(text[-200:])
                    if stats or stuck:
                        rest = missing_answer(model, text)
                        if rest:
                            yield {"t": rest}
                    if stats:
                        yield {"done": True, "tokens": stats[0], "ms": stats[1]}
                    elif stuck:                  # the engine can't be interrupted, so end it; the next message rebuilds the context
                        await gen.aclose()
                        await drop(chat_id)
                        yield {"done": True, "tokens": pieces, "ms": int((time.time() - t0) * 1000)}
                        break
            except (asyncio.CancelledError, GeneratorExit):
                await drop(chat_id)          # Stop / tab closed: the engine can't be interrupted, so reset it
                raise
            except Exception as ex:          # noqa: BLE001
                await drop(chat_id)
                yield {"error": str(ex)}
    finally:
        if not released:
            WAITING -= 1


_TOK = None


def count_context(model: str, history) -> int:
    """Tokens the model has in front of it for this conversation, in its own tokenizer (earlier plans are not kept)."""
    global _TOK
    text = "".join(f"<|im_start|>user\n{u}<|im_end|>\n<|im_start|>assistant\n{strip_plan(a) if model in PLANNED else a}<|im_end|>\n" for u, a in history)
    if _TOK is None:
        try:
            import sentencepiece
            _TOK = sentencepiece.SentencePieceProcessor(model_file=os.path.join(ROOT, "assets", "needle2", "tokenizer", "tokenizer.model"))
        except Exception:                        # noqa: BLE001   (tokenizer not installed: a close guess)
            _TOK = False
    return len(_TOK.encode(text)) if _TOK else len(text) // 4


def window(model: str) -> int:
    with open(MODELS[model], "rb") as f:         # the 4th word of the .cact header
        return int.from_bytes(f.read(16)[12:16], "little") or 512


@app.post("/api/context")
async def context(request: Request):
    """How full the model's memory is: {model, history: [[user, reply], ...]} -> {used, max}."""
    try:
        b = await request.json()
    except Exception:                            # noqa: BLE001
        raise HTTPException(400, "bad json")
    model = resolve_model(b.get("model"))
    if model not in MODELS or not can_use(model, request):
        raise HTTPException(404, "unknown model")
    return {"used": count_context(model, _clean_history(b.get("history"))), "max": window(model)}


@app.post("/api/chat")
async def chat(request: Request):
    limited(request, "chat")
    try:
        body = await request.json()
    except Exception:                            # noqa: BLE001
        raise HTTPException(400, "bad json")
    if request.headers.get("x-major-client") == "tui" and not accounts.user_for(_bearer(request)):
        raise HTTPException(401, "sign in required")        # the terminal chat requires an account; the website allows guests
    chat_id = str(body.get("chat_id", ""))
    model = resolve_model(body.get("model"))
    message = one_line(body.get("message", ""))
    if not CHAT_ID.match(chat_id) or model not in MODELS or not message:
        raise HTTPException(400, "bad request")
    if not can_use(model, request):
        raise HTTPException(404, "unknown model")
    temp = round(min(max(float(body.get("temp", 0.3)), 0.0), 1.2), 2)
    max_new = int(min(max(int(body.get("max_new", 256)), 8), 320))
    history = _clean_history(body.get("history"))
    if WAITING >= MAX_QUEUE:
        raise HTTPException(429, "busy")

    async def stream():
        async for ev in generate(chat_id, model, message, history, temp, max_new):
            yield (json.dumps(ev, ensure_ascii=False) + "\n").encode()

    return StreamingResponse(stream(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})



# ---------------------------------------------------------------- public API (OpenAI-compatible, stateless)
def _messages_to_history(messages):
    """[{role, content}...] -> (history pairs, final user message). System messages are ignored (the model has no system prompt)."""
    turns = [(m.get("role"), str(m.get("content", ""))) for m in messages if isinstance(m, dict) and m.get("role") in ("user", "assistant")]
    if not turns or turns[-1][0] != "user":
        raise HTTPException(400, "messages must end with a user message")
    hist, i = [], 0
    body = turns[:-1]
    while i + 1 < len(body) and body[i][0] == "user" and body[i + 1][0] == "assistant":
        hist.append((one_line(body[i][1]), one_line(body[i + 1][1], 2000))); i += 2
    if i != len(body):
        raise HTTPException(400, "messages must alternate user / assistant")
    return hist[-40:], one_line(turns[-1][1])


@app.get("/api/v1/models")
async def v1_models(request: Request):
    return {"object": "list", "data": [{"id": k, "object": "model", "owned_by": "major", "size_mb": round(os.path.getsize(p) / 1e6, 1),
                                         "description": MODEL_INFO.get(k, ("", k, ""))[2]} for k, p in MODELS.items() if can_use(k, request)]}


@app.post("/api/v1/chat/completions")
async def v1_chat(request: Request):
    global WAITING
    limited(request, "chat")
    try:
        body = await request.json()
    except Exception:                            # noqa: BLE001
        raise HTTPException(400, "bad json")
    model = resolve_model(body.get("model"))
    if model not in MODELS or not can_use(model, request):
        raise HTTPException(404, f"unknown model; available: {', '.join(k for k in MODELS if can_use(k, request))}")
    history, message = _messages_to_history(body.get("messages") or [])
    if not message:
        raise HTTPException(400, "empty message")
    temp = round(min(max(float(body.get("temperature", 0.3)), 0.0), 1.2), 2)
    max_new = int(min(max(int(body.get("max_tokens", 256)), 8), 320))
    if WAITING >= MAX_QUEUE:
        raise HTTPException(429, "busy, retry shortly")
    cid = "api" + os.urandom(8).hex()
    rid, created = "chatcmpl-" + os.urandom(6).hex(), int(time.time())
    chunk = lambda delta, fin=None: {"id": rid, "object": "chat.completion.chunk", "created": created, "model": model,
                                      "choices": [{"index": 0, "delta": delta, "finish_reason": fin}]}

    if body.get("stream"):
        async def sse():
            try:
                yield ("data: " + json.dumps(chunk({"role": "assistant"})) + "\n\n").encode()
                async for ev in generate(cid, model, message, history, temp, max_new):
                    if "t" in ev:
                        yield ("data: " + json.dumps(chunk({"content": ev["t"]}), ensure_ascii=False) + "\n\n").encode()
                    elif ev.get("error"):
                        yield ("data: " + json.dumps({"error": {"message": ev["error"]}}) + "\n\n").encode()
                    elif ev.get("done"):
                        yield ("data: " + json.dumps(chunk({}, "stop")) + "\n\ndata: [DONE]\n\n").encode()
            finally:
                await drop(cid)                   # API calls are stateless: free the engine
        return StreamingResponse(sse(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    text, stats, err = "", None, None
    try:
        async for ev in generate(cid, model, message, history, temp, max_new):
            text += ev.get("t", "")
            stats = (ev["tokens"], ev["ms"]) if ev.get("done") else stats
            err = ev.get("error", err)
    finally:
        await drop(cid)
    if err:
        raise HTTPException(500, err)
    sp = re.match(r"^\s*Thinking:\s*(.*?)\s*Answer:\s*(.*)$", text.strip(), re.S)
    msg = {"role": "assistant", "content": text.strip()}
    if sp:                                        # extra field: the visible reasoning, split from the answer
        msg["reasoning"], msg["content"] = sp.group(1).strip(), sp.group(2).strip()
    return {"id": rid, "object": "chat.completion", "created": created, "model": model,
            "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}],
            "usage": {"completion_tokens": stats[0] if stats else 0, "ms": stats[1] if stats else 0}}


@app.get("/api")
@app.get("/api/")
async def api_docs():
    return FileResponse(os.path.join(HERE, "api.html"), headers={"Cache-Control": "no-cache"})


@app.get("/paper")
@app.get("/paper/")
async def paper_page():
    return FileResponse(os.path.join(HERE, "paper.html"), headers={"Cache-Control": "no-cache"})


@app.get("/blog")
@app.get("/blog/")
@app.get("/blog/{post}")
@app.get("/blog/{post}/")
async def blog_page(post: str = ""):               # built by tools/build_blog.py; only names that exist there are served
    root = os.path.join(HERE, "blog")
    if post and post not in (os.listdir(root) if os.path.isdir(root) else []):
        raise HTTPException(404, "no such post")
    f = os.path.join(root, post, "index.html")
    if not os.path.isfile(f):
        raise HTTPException(404, "no such post")
    return FileResponse(f, headers={"Cache-Control": "no-cache"})


@app.get("/")
async def index():                                 # landing page
    return FileResponse(os.path.join(HERE, "index.html"), headers={"Cache-Control": "no-cache"})


@app.get("/chat")
@app.get("/chat/")
async def chat_page():                             # the chat app
    return FileResponse(os.path.join(HERE, "chat.html"), headers={"Cache-Control": "no-cache"})


@app.get("/config.json")
async def site_config():                              # the current backend link, read by the static site and the terminal chat
    return FileResponse(os.path.join(HERE, "config.json"), headers={"Cache-Control": "no-cache"})


for name in ("favicon.svg", "favicon.png"):
    app.add_api_route("/" + name, (lambda n=name: FileResponse(os.path.join(HERE, n))), methods=["GET"], include_in_schema=False)
class FreshFiles(StaticFiles):
    """Static files that the browser must revalidate (ETag) every time, so a redeploy is never hidden by a cached script."""
    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        r.headers["Cache-Control"] = "no-cache"
        return r


for d in ("css", "js", "assets", "fonts"):
    app.mount("/" + d, FreshFiles(directory=os.path.join(HERE, d)), name=d)


if __name__ == "__main__":
    if not MODELS:
        raise SystemExit("no model files found (major_v*.cact / major.cact)")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning", access_log=False)
