"""Owner accounts: passwords, signing in, and the session cookie's token."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from threading import Lock

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import times
from app.config import settings
from app.db.connection import transaction
from app.db.models import User
from app.errors import ApiError

SESSION_LASTS = timedelta(hours=12)
MIN_PASSWORD = 10
TRIES, TRY_PERIOD = 5, timedelta(minutes=15)

# Passwords. scrypt is slow on purpose, so a stolen hash is hard to guess.

SCRYPT = {"n": 2**15, "r": 8, "p": 3, "maxmem": 2**26}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, **SCRYPT).hex()}"


def _is_password(password: str, saved: str) -> bool:
    salt, expected = saved.split("$")
    found = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **SCRYPT)
    return hmac.compare_digest(found.hex(), expected)


# Checked when the email is unknown, so the answer takes just as long and gives nothing away.
NOBODY = hash_password(secrets.token_hex())


# Wrong tries, for each email. Kept in memory, so a restart forgets them.

_tries: dict[str, list[datetime]] = {}
_tries_lock = Lock()


def _start_try(email: str) -> None:
    """Counts as wrong until the password is right, so many tries at once can't get past the limit."""
    now = times.now()
    with _tries_lock:
        for known in list(_tries):
            _tries[known] = [at for at in _tries[known] if now - at < TRY_PERIOD]
            if not _tries[known]:
                del _tries[known]
        if len(_tries.get(email, [])) >= TRIES:
            raise ApiError("too_many_requests", "Too many wrong tries. Wait 15 minutes, then try again.")
        _tries.setdefault(email, []).append(now)


def _forget_tries(email: str) -> None:
    with _tries_lock:
        _tries.pop(email, None)


# The token: user.expires.signature. The password hash is part of what is signed,
# so a new password ends every old session.


def _sign(user: User, expires: int) -> str:
    signed = f"{user.id}.{expires}.{user.password_hash}"
    return hmac.new(settings.session_secret.encode(), signed.encode(), hashlib.sha256).hexdigest()


def _shape(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


def sign_in(db: Session, email: str, password: str) -> tuple[dict, str]:
    """The user and a session token. Never says whether the email exists."""
    email = email.strip().lower()
    _start_try(email)
    user = db.scalar(select(User).where(User.email == email))
    if not _is_password(password, user.password_hash if user else NOBODY) or user is None:
        raise ApiError("wrong_login", "The email or password is wrong.")
    _forget_tries(email)
    expires = int((times.now() + SESSION_LASTS).timestamp())
    return _shape(user), f"{user.id}.{expires}.{_sign(user, expires)}"


def signed_in(db: Session, token: str | None) -> dict:
    """Who this token belongs to. Raises not_signed_in when it is missing, forged or too old."""
    problem = ApiError("not_signed_in", "Please sign in.")
    try:
        user_id, expires, signature = (token or "").split(".")
        user_id, expires = int(user_id), int(expires)
    except ValueError:
        raise problem from None
    if expires < times.now().timestamp():
        raise problem
    user = db.get(User, user_id) if user_id < 2**31 else None
    if user is None or not hmac.compare_digest(signature.encode(), _sign(user, expires).encode()):
        raise problem
    return _shape(user)


def save_account(db: Session, name: str, email: str, password: str, role: str = "owner") -> bool:
    """Create an account, or give an existing one a new name and password. True when it is new."""
    if len(password) < MIN_PASSWORD:
        raise ApiError("invalid_input", f"Use at least {MIN_PASSWORD} characters for the password.")
    email = email.strip().lower()
    with transaction(db):
        user = db.scalar(select(User).where(User.email == email))
        is_new = user is None
        if is_new:
            user = User(email=email, role=role)
            db.add(user)
        user.name, user.password_hash = name.strip(), hash_password(password)
    return is_new
