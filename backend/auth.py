import hashlib
import logging
import os
import sqlite3
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

import metrics
from db import get_conn

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")   # set a real one outside dev
ALGORITHM = "HS256"
COOKIE_NAME = "session"
TTL_HOURS = 8

logger = logging.getLogger("app.auth")
router = APIRouter(prefix="/api/auth", tags=["auth"])

# Used so a login for an unknown email takes about as long as a wrong password.
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt())


def _fingerprint(email: str) -> str:
    """Short hash so repeated attempts against one account can be spotted without logging the email."""
    return hashlib.sha256(email.lower().encode()).hexdigest()[:12]


class Credentials(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: str = Field(min_length=8, max_length=72)


def _set_session(response: Response, user_id: int):
    token = jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(timezone.utc) + timedelta(hours=TTL_HOURS)},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    # HttpOnly: JavaScript can't read it. SameSite=Lax: blocks most cross-site request forgery.
    # Add secure=True when serving over HTTPS.
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax", max_age=TTL_HOURS * 3600)


def _reject_session(reason: str):
    metrics.AUTH_EVENTS.labels("session", "invalid").inc()
    logger.warning("session_rejected", extra={"reason": reason})
    raise HTTPException(status_code=401, detail="Invalid or expired session")


def get_current_user(request: Request) -> dict:
    """Dependency: returns {'id', 'email'} or raises 401. Used by every protected route."""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")   # normal for anonymous visitors
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        _reject_session("bad_or_expired_token")
    conn = get_conn()
    row = conn.execute("SELECT id, email FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if row is None:
        _reject_session("user_not_found")
    return dict(row)


@router.post("/register", status_code=201)
def register(body: Credentials, response: Response):
    if len(body.password.encode()) > 72:      # bcrypt's hard limit is 72 bytes
        raise HTTPException(status_code=422, detail="Password too long")
    pw_hash = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
    email = body.email.lower()
    conn = get_conn()
    try:
        cur = conn.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", (email, pw_hash))
        conn.commit()
    except sqlite3.IntegrityError:
        metrics.AUTH_EVENTS.labels("register", "duplicate").inc()
        logger.warning("register_duplicate", extra={"email_fingerprint": _fingerprint(email)})
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    finally:
        conn.close()
    metrics.AUTH_EVENTS.labels("register", "success").inc()
    logger.info("user_registered", extra={"user_id": cur.lastrowid})
    _set_session(response, cur.lastrowid)
    return {"id": cur.lastrowid, "email": email}


@router.post("/login")
def login(body: Credentials, response: Response):
    conn = get_conn()
    row = conn.execute("SELECT id, email, password_hash FROM users WHERE email = ?",
                       (body.email.lower(),)).fetchone()
    conn.close()
    hashed = row["password_hash"].encode() if row else _DUMMY_HASH
    ok = len(body.password.encode()) <= 72 and bcrypt.checkpw(body.password.encode(), hashed)
    if row is None or not ok:
        metrics.AUTH_EVENTS.labels("login", "failure").inc()
        logger.warning("login_failed", extra={
            "email_fingerprint": _fingerprint(body.email),
            "reason": "unknown_email" if row is None else "credential_mismatch",
        })
        # Same message for both cases so attackers can't discover which emails exist.
        raise HTTPException(status_code=401, detail="Invalid email or password")
    metrics.AUTH_EVENTS.labels("login", "success").inc()
    logger.info("login_succeeded", extra={"user_id": row["id"]})
    _set_session(response, row["id"])
    return {"id": row["id"], "email": row["email"]}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}


@router.get("/me")
def me(request: Request):
    return get_current_user(request)