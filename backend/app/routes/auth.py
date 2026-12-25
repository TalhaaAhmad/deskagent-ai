"""Signing in and out of the dashboard. See docs/API.md, section 7."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.connection import get_db
from app.schemas import User
from app.services import accounts

COOKIE = "session"

router = APIRouter(prefix="/api/auth", tags=["sign in"])

Db = Annotated[Session, Depends(get_db)]


def signed_in(db: Db, session: Annotated[str | None, Cookie()] = None) -> dict:
    """The signed-in user. Every /api/owner endpoint depends on this."""
    return accounts.signed_in(db, session)


class Login(BaseModel):
    email: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=200)


@router.post("/login")
def login(body: Login, request: Request, response: Response, db: Db) -> User:
    user, token = accounts.sign_in(db, body.email, body.password)
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(accounts.SESSION_LASTS.total_seconds()),
        httponly=True,  # JavaScript can't read it
        samesite="lax",  # another website can't use it to change anything
        secure=request.url.scheme == "https",
    )
    return user


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE, httponly=True, samesite="lax")


@router.get("/me")
def me(user: Annotated[dict, Depends(signed_in)]) -> User:
    return user
