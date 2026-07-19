"""Test configuration.

The suite runs against SQLite and demo mode so it is fast, hermetic, and needs
no Postgres, no API key, and no SMTP. The environment is set before the app is
imported because settings are read at import time.
"""
import os
import tempfile
import uuid

import pytest

TMP = tempfile.mkdtemp(prefix="fc-tests-")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{TMP}/test.db")
os.environ.setdefault("UPLOAD_DIR", f"{TMP}/uploads")
os.environ.setdefault("ARTIFACT_DIR", f"{TMP}/artifacts")
os.environ.setdefault("OPENAI_API_KEY", "")
os.environ.setdefault("SMTP_HOST", "")
os.environ.setdefault("SECRET_KEY", "test-secret-key")

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.security import verify_code  # noqa: E402
from app import models  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _database():
    init_db()


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


def _read_code(email: str) -> str:
    """Recover the plain code from its hash, which only a test may do."""
    db = SessionLocal()
    entry = (
        db.query(models.LoginCode)
        .filter_by(email=email)
        .order_by(models.LoginCode.created_at.desc())
        .first()
    )
    db.close()
    return next(f"{i:06d}" for i in range(1_000_000) if verify_code(f"{i:06d}", entry.code_hash))


@pytest.fixture
def auth(client):
    """Return an auth header factory for a given email.

    Each call defaults to a fresh address because request-code is rate limited
    per email, which is exactly what we want in production and would otherwise
    make the suite fail once it crossed the threshold.
    """
    def _login(email: str | None = None) -> dict:
        email = email or f"user-{uuid.uuid4().hex[:10]}@example.com"
        client.post("/auth/request-code", json={"email": email})
        token = client.post(
            "/auth/verify", json={"email": email, "code": _read_code(email)}
        ).json()["token"]
        return {"Authorization": f"Bearer {token}"}
    return _login
