"""Accounts: sign up, log in, wrong passwords, token lifecycle, per-user chats, size caps, rate limiting."""
import importlib
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web"))


@pytest.fixture()
def acc(tmp_path, monkeypatch):
    monkeypatch.setenv("MAJOR_DB", str(tmp_path / "a.db"))
    import accounts
    return importlib.reload(accounts)


def test_signup_login_and_token(acc):
    r = acc.signup("Ana_1", "correct horse battery")
    assert r["user"] == "Ana_1" and acc.user_for(r["token"])[1] == "Ana_1"          # shown as typed
    assert acc.login("ANA_1", "correct horse battery")["user"] == "ANA_1"          # looked up case-insensitively; shown as typed at sign-in
    assert acc.login("ana_1", "correct horse battery")["user"] == "ana_1"          # signing in with other capitals re-labels the account
    acc.logout(r["token"])
    assert acc.user_for(r["token"]) is None


def test_bad_input_and_duplicates(acc):
    for bad in ("ab", "has space", "x" * 40, "-lead"):
        with pytest.raises(acc.AuthError):
            acc.signup(bad, "long enough pw")
    with pytest.raises(acc.AuthError):
        acc.signup("okname", "short")
    acc.signup("okname", "long enough pw")
    with pytest.raises(acc.AuthError) as e:
        acc.signup("OKNAME", "another long pw")
    assert e.value.status == 409


def test_wrong_password_and_lockout(acc):
    acc.signup("bob_1", "bob has a long pw")
    codes = []
    for _ in range(7):
        try:
            acc.login("bob_1", "wrong wrong wrong", "1.2.3.4")
        except acc.AuthError as e:
            codes.append(e.status)
    assert codes[:2] == [401, 401] and codes[-1] == 429


def test_chats_are_private_and_capped(acc):
    a, b = acc.signup("user_a", "password a long")["token"], acc.signup("user_b", "password b long")["token"]
    ua, ub = acc.user_for(a)[0], acc.user_for(b)[0]
    acc.save_chat(ua, "chat_00001", {"title": "t", "turns": [{"u": "hi", "a": "hello"}]})
    assert [c["id"] for c in acc.list_chats(ua)] == ["chat_00001"] and acc.list_chats(ub) == []
    with pytest.raises(acc.AuthError):
        acc.save_chat(ua, "bad id!", {})
    with pytest.raises(acc.AuthError) as e:
        acc.save_chat(ua, "chat_00002", {"turns": [{"u": "x" * 2000, "a": "y" * 4000}] * 100})
    assert e.value.status == 413
    acc.delete_chat(ua, "chat_00001")
    assert acc.list_chats(ua) == []


def test_avatar(acc):
    uid = acc.user_for(acc.signup("pic_user", "a long password")["token"])[0]
    assert acc.get_avatar(uid) == ""
    assert acc.set_avatar(uid, "12:3") == "12:3" and acc.get_avatar(uid) == "12:3"
    for bad in ("<b>", "1:2:3", "999:1", None, 5, "1:2\n"):
        with pytest.raises(acc.AuthError):
            acc.set_avatar(uid, bad)
    acc.set_avatar(uid, "")
    assert acc.get_avatar(uid) == ""
