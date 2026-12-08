"""Accounts and saved chats for the Major server (SQLite, stdlib only).

  users:    username (lowercase, for lookups), display name (as typed), scrypt password hash + salt
  sessions: bearer tokens, stored only as SHA-256 hashes, 90 day expiry
  chats:    one JSON document per chat per user (id, title, model, turns...), size-capped

No email, no verification, no recovery: a lost password means a new account. The database lives in var/accounts.db (git-ignored).
Failed logins are rate-limited per username and per client address.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time

DB_PATH = os.environ.get("MAJOR_DB", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "var", "accounts.db"))
USER_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,31}$")
TOKEN_DAYS = 90
MAX_CHATS = 200
MAX_CHAT_BYTES = 96_000
_lock = threading.Lock()
_fails: dict[str, list[float]] = {}


class AuthError(Exception):
    def __init__(self, msg, status=400):
        super().__init__(msg)
        self.status = status


def _db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=10)
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript("""
      CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, salt BLOB NOT NULL, hash BLOB NOT NULL, created REAL NOT NULL);
      CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created REAL NOT NULL, expires REAL NOT NULL, client TEXT);
      CREATE TABLE IF NOT EXISTS chats(user_id INTEGER NOT NULL, id TEXT NOT NULL, doc TEXT NOT NULL, updated REAL NOT NULL, PRIMARY KEY(user_id, id));
    """)
    cols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
    if "display" not in cols:                       # older databases: show the stored (lowercase) name until the user signs up fresh
        c.execute("ALTER TABLE users ADD COLUMN display TEXT")
        c.execute("UPDATE users SET display = name WHERE display IS NULL")
    if "avatar" not in cols:                        # "<emoji index>:<background index>" chosen on the website; empty = the letter avatar
        c.execute("ALTER TABLE users ADD COLUMN avatar TEXT NOT NULL DEFAULT ''")
    return c


def _scrypt(pw: str, salt: bytes) -> bytes:
    return hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)


def _throttle(key: str, ok: bool | None = None):
    """Lock a username or address for 60 s after 5 failures in 5 minutes. ok=None checks, True clears, False records a failure."""
    now = time.time()
    with _lock:
        f = [t for t in _fails.get(key, []) if now - t < 300]
        if ok is True:
            _fails.pop(key, None)
            return
        if ok is False:
            f.append(now)
        _fails[key] = f
        if len(f) >= 5 and now - f[-1] < 60:
            raise AuthError("Too many attempts. Wait a minute and try again.", 429)


def _issue(c, uid: int, client: str) -> str:
    tok = secrets.token_urlsafe(32)
    now = time.time()
    c.execute("INSERT INTO sessions VALUES(?,?,?,?,?)", (hashlib.sha256(tok.encode()).hexdigest(), uid, now, now + TOKEN_DAYS * 86400, client))
    c.execute("DELETE FROM sessions WHERE expires < ?", (now,))
    return tok


def signup(name: str, password: str, addr: str = "", client: str = "web"):
    shown = (name or "").strip()
    name = shown.lower()                           # lookups are case-insensitive: "Yixuan" and "yixuan" are the same account
    if not USER_RE.match(name):
        raise AuthError("Username: 3-32 characters, letters, numbers, . _ - (start with a letter or number).")
    if not isinstance(password, str) or not 8 <= len(password) <= 200:
        raise AuthError("Password must be 8 to 200 characters.")
    _throttle("addr:" + addr)
    salt = secrets.token_bytes(16)
    with _db() as c:
        try:
            cur = c.execute("INSERT INTO users(name,salt,hash,created,display) VALUES(?,?,?,?,?)", (name, salt, _scrypt(password, salt), time.time(), shown))
        except sqlite3.IntegrityError:
            _throttle("addr:" + addr, False)
            raise AuthError("That username is taken.", 409)
        return {"token": _issue(c, cur.lastrowid, client), "user": shown}


def login(name: str, password: str, addr: str = "", client: str = "web"):
    shown = (name or "").strip()
    name = shown.lower()
    _throttle("user:" + name); _throttle("addr:" + addr)
    with _db() as c:
        row = c.execute("SELECT id,salt,hash,display FROM users WHERE name=?", (name,)).fetchone()
        good = bool(row) and hmac.compare_digest(_scrypt(password or "", row[1]), row[2]) if row else (_scrypt(password or "", b"\0" * 16) and False)
        if not good:
            _throttle("user:" + name, False); _throttle("addr:" + addr, False)
            raise AuthError("Wrong username or password.", 401)
        _throttle("user:" + name, True)
        if shown != row[3]:                         # typing the name with different capitals at sign-in changes how it is displayed
            c.execute("UPDATE users SET display=? WHERE id=?", (shown, row[0]))
        return {"token": _issue(c, row[0], client), "user": shown}


def user_for(token: str):
    """-> (user_id, name) or None"""
    if not token:
        return None
    h = hashlib.sha256(token.encode()).hexdigest()
    with _db() as c:
        r = c.execute("SELECT s.user_id,COALESCE(u.display,u.name) FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?", (h, time.time())).fetchone()
    return (r[0], r[1]) if r else None


def get_avatar(uid: int) -> str:
    with _db() as c:
        r = c.execute("SELECT avatar FROM users WHERE id=?", (uid,)).fetchone()
    return (r and r[0]) or ""


def set_avatar(uid: int, avatar) -> str:
    if avatar != "" and not (isinstance(avatar, str) and re.fullmatch(r"[0-9]{1,2}:[0-9]{1,2}", avatar)):
        raise AuthError("bad avatar")
    with _db() as c:
        c.execute("UPDATE users SET avatar=? WHERE id=?", (avatar, uid))
    return avatar


def logout(token: str):
    with _db() as c:
        c.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))


def list_chats(uid: int):
    with _db() as c:
        rows = c.execute("SELECT doc FROM chats WHERE user_id=? ORDER BY updated DESC", (uid,)).fetchall()
    return [json.loads(r[0]) for r in rows]


def save_chat(uid: int, chat_id: str, doc: dict):
    if not re.match(r"^[A-Za-z0-9_-]{6,48}$", chat_id):
        raise AuthError("bad chat id")
    doc = {"id": chat_id, "title": str(doc.get("title", ""))[:120], "model": str(doc.get("model", ""))[:40], "created": doc.get("created"), "updated": doc.get("updated"),
           "turns": [{"u": str(t.get("u", ""))[:2000], "a": str(t.get("a", ""))[:4000], "meta": t.get("meta") if isinstance(t.get("meta"), dict) else {}} for t in (doc.get("turns") or [])[:200]]}
    raw = json.dumps(doc, ensure_ascii=False)
    if len(raw.encode()) > MAX_CHAT_BYTES:
        raise AuthError("That chat is too long to save.", 413)
    with _db() as c:
        n = c.execute("SELECT COUNT(*) FROM chats WHERE user_id=? AND id<>?", (uid, chat_id)).fetchone()[0]
        if n >= MAX_CHATS:
            raise AuthError("Chat limit reached (200). Delete some chats first.", 409)
        c.execute("INSERT INTO chats VALUES(?,?,?,?) ON CONFLICT(user_id,id) DO UPDATE SET doc=excluded.doc, updated=excluded.updated", (uid, chat_id, raw, time.time()))
    return doc


def delete_chat(uid: int, chat_id: str | None):
    with _db() as c:
        if chat_id:
            c.execute("DELETE FROM chats WHERE user_id=? AND id=?", (uid, chat_id))
        else:
            c.execute("DELETE FROM chats WHERE user_id=?", (uid,))
