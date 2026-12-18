"""Organiser authentication: PBKDF2 passwords, hashed bearer sessions."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import timedelta

from fastapi import Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AuthSession, User, utc_now

SESSION_DAYS = 7
PBKDF2_ITERATIONS = 310_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt_hex, digest_hex = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_session(db: Session, user_id: str) -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    expires = utc_now() + timedelta(days=SESSION_DAYS)
    db.add(AuthSession(token_hash=token_hash(token), user_id=user_id, expires_at=expires))
    db.flush()
    return token, expires.isoformat()


def bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Organiser login required.")
    token = authorization[7:].strip()
    if not token:
        raise HTTPException(401, "Organiser login required.")
    return token


def current_user(db: Session, authorization: str | None = Header(default=None)) -> User:
    token = bearer_token(authorization)
    user = db.scalar(
        select(User).join(AuthSession, AuthSession.user_id == User.id).where(
            AuthSession.token_hash == token_hash(token),
            AuthSession.expires_at > utc_now(),
        )
    )
    if user is None:
        raise HTTPException(401, "Session expired or invalid. Please log in again.")
    return user
