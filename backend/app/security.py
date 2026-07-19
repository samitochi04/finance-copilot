"""JWT session tokens and login code hashing.

Sessions are stateless JWTs valid for SESSION_DAYS (default 30). Accounts are
persistent in the database, so an expired session simply requires the user to
verify their email again while keeping all of their projects and history.
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from jose import JWTError, jwt

from .config import settings

ALGO = "HS256"
DOWNLOAD_SCOPE = "download"


def generate_login_code() -> str:
    """Six digit numeric code, easy to read and type."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(code: str) -> str:
    return hmac.new(settings.secret_key.encode(), code.encode(), hashlib.sha256).hexdigest()


def verify_code(code: str, code_hash: str) -> bool:
    return hmac.compare_digest(hash_code(code), code_hash)


def create_session_token(user_id: str, email: str) -> str:
    now = datetime.utcnow()
    payload = {
        "sub": user_id,
        "email": email,
        "iat": now,
        "exp": now + timedelta(days=settings.session_days),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGO)


def decode_session_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGO])
    except JWTError:
        return None
    # A download token must never be accepted as a full session.
    if payload.get("scope") == DOWNLOAD_SCOPE:
        return None
    return payload


def create_download_token(user_id: str, artifact_id: str, minutes: int = 10) -> str:
    """Short lived, single artifact token for direct browser links.

    Scoped and bound to one artifact id, so a leaked link cannot be replayed as
    a session or used to reach any other file.
    """
    now = datetime.utcnow()
    payload = {
        "sub": user_id,
        "artifact": artifact_id,
        "scope": DOWNLOAD_SCOPE,
        "iat": now,
        "exp": now + timedelta(minutes=minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGO)


def decode_download_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGO])
    except JWTError:
        return None
    if payload.get("scope") != DOWNLOAD_SCOPE:
        return None
    return payload
