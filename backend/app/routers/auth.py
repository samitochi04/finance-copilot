"""Passwordless email verification: request a code, verify, receive a session.

Flow:
  POST /auth/request-code   email in, code emailed (or logged in dev)
  POST /auth/verify         email + code in, JWT session out (valid 30 days)
  GET  /auth/me             current user from bearer token

Accounts are created on first successful verification and persist afterward.
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..email_service import EmailDeliveryError, send_login_code
from ..models import LoginCode, User
from ..schemas import AuthOut, RequestCodeIn, UserOut, VerifyCodeIn
from ..security import (
    create_session_token,
    generate_login_code,
    hash_code,
    verify_code,
)

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_ATTEMPTS = 5
MAX_CODES_PER_WINDOW = 5
RATE_WINDOW_MINUTES = 15


@router.post("/request-code")
async def request_code(payload: RequestCodeIn, db: Session = Depends(get_db)):
    email = payload.email.lower()

    # Throttle per address so the endpoint cannot be used to spam an inbox or
    # burn through a provider's sending quota.
    since = datetime.utcnow() - timedelta(minutes=RATE_WINDOW_MINUTES)
    recent = (
        db.query(LoginCode)
        .filter(LoginCode.email == email, LoginCode.created_at >= since)
        .count()
    )
    if recent >= MAX_CODES_PER_WINDOW:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many codes requested. Please wait a few minutes and try again.",
        )

    code = generate_login_code()
    entry = LoginCode(
        email=email,
        code_hash=hash_code(code),
        expires_at=datetime.utcnow() + timedelta(minutes=settings.code_ttl_minutes),
    )
    db.add(entry)
    db.commit()

    try:
        await send_login_code(email, code)
    except EmailDeliveryError:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "We could not send the email. Please check the address or try again shortly.",
        ) from None

    return {"ok": True, "message": "Verification code sent"}


@router.post("/verify", response_model=AuthOut)
def verify(payload: VerifyCodeIn, db: Session = Depends(get_db)):
    email = payload.email.lower()
    entry = (
        db.query(LoginCode)
        .filter(LoginCode.email == email, LoginCode.consumed.is_(False))
        .order_by(LoginCode.created_at.desc())
        .first()
    )
    if not entry:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Request a code first")
    if entry.expires_at < datetime.utcnow():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Code expired, request a new one")
    if entry.attempts >= MAX_ATTEMPTS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts")

    entry.attempts += 1
    db.commit()

    if not verify_code(payload.code.strip(), entry.code_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Incorrect code")

    entry.consumed = True
    db.commit()

    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(email=email)
        db.add(user)
        db.commit()
        db.refresh(user)

    token = create_session_token(user.id, user.email)
    return AuthOut(token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)
