from datetime import timedelta

import pytest

from app import times
from app.main import app
from app.services import accounts

EMAIL, PASSWORD = "owner@example.com", "a-made-up-password"


@pytest.fixture
def account(db):
    accounts._tries.clear()
    accounts.save_account(db, "Owner", EMAIL, PASSWORD)


def login(visitor, email=EMAIL, password=PASSWORD):
    return visitor.post("/api/auth/login", json={"email": email, "password": password})


def test_every_owner_endpoint_needs_a_sign_in(visitor):
    """Also the ones somebody adds later."""
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            if path.startswith("/api/owner"):
                response = visitor.request(method, path.replace("{id}", "1"), json={})
                assert response.status_code == 401, (method, path)
                assert response.json()["error"]["code"] == "not_signed_in"
                checked += 1
    assert checked >= 13


def test_signing_in_and_out(visitor, account):
    assert visitor.get("/api/auth/me").status_code == 401
    response = login(visitor, email=" Owner@Example.com ")
    assert response.status_code == 200
    assert response.json() == {"id": 1, "name": "Owner", "email": EMAIL, "role": "owner"}
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" not in cookie
    assert visitor.get("/api/auth/me").json() == response.json()
    assert visitor.get("/api/owner/requests").status_code == 200
    assert visitor.post("/api/auth/logout").status_code == 204
    assert visitor.get("/api/owner/requests").status_code == 401


def test_a_wrong_login_never_says_which_part_is_wrong(visitor, account):
    wrong_password, wrong_email = login(visitor, password="x"), login(visitor, email="nobody@example.com")
    assert wrong_password.status_code == wrong_email.status_code == 401
    assert wrong_password.json() == wrong_email.json()
    assert wrong_password.json()["error"]["code"] == "wrong_login"


def test_five_wrong_tries_block_the_email_for_a_while(visitor, account, monkeypatch):
    for _ in range(5):
        assert login(visitor, password="x").status_code == 401
    assert login(visitor).json()["error"]["code"] == "too_many_requests"  # even the right password
    later = times.now() + timedelta(minutes=16)
    monkeypatch.setattr(times, "now", lambda: later)
    assert login(visitor).status_code == 200


def test_a_right_password_forgets_the_wrong_tries(visitor, account):
    for _ in range(2):
        for _ in range(4):
            login(visitor, password="x")
        assert login(visitor).status_code == 200


def test_a_forged_or_old_cookie_is_refused(visitor, account, monkeypatch):
    login(visitor)
    token = visitor.cookies["session"]
    user, expires, signature = token.split(".")
    for bad in ("", "x", "1.2", f"2.{expires}.{signature}", f"{user}.{int(expires) + 1}.{signature}", f"{user}.{expires}.é"):
        visitor.cookies.clear()
        response = visitor.get("/api/auth/me", headers={"Cookie": f"session={bad}".encode()})
        assert response.status_code == 401, bad
    later = times.now() + timedelta(hours=13)
    monkeypatch.setattr(times, "now", lambda: later)
    assert visitor.get("/api/auth/me", headers={"Cookie": f"session={token}"}).status_code == 401


def test_a_new_password_ends_old_sessions(visitor, account, db):
    login(visitor)
    assert accounts.save_account(db, "Owner", EMAIL, "another-made-up-one") is False
    assert visitor.get("/api/auth/me").status_code == 401
    assert login(visitor, password="another-made-up-one").status_code == 200


def test_only_a_hash_of_the_password_is_stored(account, db):
    from app.db.models import User

    saved = db.get(User, 1).password_hash
    assert PASSWORD not in saved and accounts.hash_password(PASSWORD) != saved  # a new salt every time


def test_a_short_password_is_refused(db):
    with pytest.raises(accounts.ApiError):
        accounts.save_account(db, "Owner", EMAIL, "short")
