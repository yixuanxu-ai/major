"""Where the terminal chat keeps its settings and sign-in, and how it finds the chat server ("the current link")."""
from __future__ import annotations

import json
import os
import urllib.request

CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "major-chat")
SETTINGS = os.path.join(CONFIG_DIR, "settings.json")
AUTH = os.path.join(CONFIG_DIR, "auth.json")
# Public pointer to the current backend (the static site publishes it). Used only when nothing else says where the server is.
POINTER = "https://yixuanxu-ai.github.io/major/config.json"
DEFAULTS = {"theme": "noir", "temp": 0.3, "max_new": 256}


def _read(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:                                        # noqa: BLE001
        return default


def _write(path, data, private=False):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    if private:
        os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def load_settings() -> dict:
    s = {**DEFAULTS, **_read(SETTINGS, {})}
    if s.get("max_new") == 120:                              # the old default
        s["max_new"] = 256
    if s.get("theme") == "major":                            # renamed
        s["theme"] = "noir"
    return s


def save_settings(s: dict):
    _write(SETTINGS, s)


def load_auth() -> dict:
    return _read(AUTH, {})


def save_auth(a: dict):
    _write(AUTH, a, private=True)                            # the token is a credential: owner-only file


def clear_auth():
    try:
        os.remove(AUTH)
    except FileNotFoundError:
        pass


def repo_root():
    """The source checkout this package lives in (has web/ and build/), or None for a pip install."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return root if os.path.isdir(os.path.join(root, "web")) else None


def resolve_link(cli_value: str = "") -> str:
    """--api, $MAJOR_API, the saved link, the repo's web/config.json, then the published pointer. '' if none is found."""
    for v in (cli_value, os.environ.get("MAJOR_API", ""), load_settings().get("link", "")):
        if v:
            return v.rstrip("/")
    root = repo_root()
    if root:
        v = _read(os.path.join(root, "web", "config.json"), {}).get("api_base", "")
        if v:
            return v.rstrip("/")
    try:
        with urllib.request.urlopen(POINTER, timeout=6) as r:
            return json.load(r).get("api_base", "").rstrip("/")
    except Exception:                                        # noqa: BLE001
        return ""
