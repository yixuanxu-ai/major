"""major-chat: entry point. Signs you in (an account is required), then opens the full-screen chat.

    major-chat                 sign in if needed, then chat
    major-chat --local         use the local engine instead of the hosted server (needs a source checkout, built engine and model file)
    major-chat --api URL       use another server
    major-chat logout          forget the saved sign-in
"""
from __future__ import annotations

import argparse
import getpass
import sys

from . import __version__
from .client import Api, ApiError, local_paths
from .config import clear_auth, load_auth, load_settings, resolve_link, save_auth, save_settings


def ask(label, secret=False):
    try:
        return (getpass.getpass(label) if secret else input(label)).strip() if not secret else getpass.getpass(label)
    except (EOFError, KeyboardInterrupt):
        print(); raise SystemExit(1)


def sign_in(link) -> tuple[Api, str]:
    """Use the saved token if it still works, otherwise ask the user to sign in or create an account."""
    saved = load_auth()
    if saved.get("token") and saved.get("link") == link:
        api = Api(link, saved["token"])
        try:
            return api, api.me()
        except ApiError as e:
            if e.status not in (401, 403):
                raise SystemExit(f"Cannot reach the Major server at {link}\n  {e}\n(it may be offline, or you may not be on its network. Use --api URL for another server.)")
            clear_auth()
    print("\n  MAJOR  ·  sign in to chat\n")
    while True:
        choice = (ask("  [l] sign in   [c] create an account   [q] quit  > ") or "l").lower()[:1]
        if choice == "q":
            raise SystemExit(0)
        if choice not in ("l", "c"):
            continue
        user = ask("  username: ")
        pw = ask("  password: ", secret=True)
        if choice == "c":
            if ask("  repeat password: ", secret=True) != pw:
                print("  passwords do not match\n"); continue
        api = Api(link)
        try:
            r = api.signup(user, pw) if choice == "c" else api.login(user, pw)
        except ApiError as e:
            print(f"  {e}\n")
            if not e.status:
                raise SystemExit(1)
            continue
        api.token = r["token"]
        save_auth({"link": link, "token": r["token"], "user": r["user"]})
        print(f"  signed in as {r['user']}\n")
        return api, r["user"]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="major-chat", description="Chat with Major in your terminal.")
    ap.add_argument("command", nargs="?", choices=["chat", "login", "logout"], default="chat")
    ap.add_argument("--api", default="", help="server URL (default: the current link)")
    ap.add_argument("--local", action="store_true", help="use the local engine (source checkout only)")
    ap.add_argument("--theme", default="", help="start with this theme")
    ap.add_argument("--version", action="version", version=f"major-chat {__version__}")
    a = ap.parse_args(argv)
    if a.command == "logout":
        clear_auth(); print("signed out"); return
    link = resolve_link(a.api)
    if not link:
        link = ask("Server URL (the Major link): ").rstrip("/")
        if not link:
            raise SystemExit("no server link")
    s = load_settings()
    if a.api:
        s["link"] = link
    if a.theme:
        s["theme"] = a.theme
    api, user = sign_in(link)
    save_settings(s)
    if a.command == "login":
        return
    if a.local and not local_paths():
        raise SystemExit("--local needs a source checkout with a built engine and models/major-1.cact (see install_tui.sh)")
    from .app import ChatApp
    while True:
        try:
            models = api.models()
        except ApiError:
            models = None
        if a.local and models:                               # the King-1 Preview is server only: offline mode has just the chip model
            models = [m for m in models if m["id"] == "major-1"] or None
        r = ChatApp(api, user, s, "local" if a.local else "hosted", models).run()
        if r == "logout":
            print("signed out"); return
        return


if __name__ == "__main__":
    main()
