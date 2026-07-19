"""Pydantic request and response schemas."""
import json
from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, field_validator


class RequestCodeIn(BaseModel):
    email: EmailStr


class VerifyCodeIn(BaseModel):
    email: EmailStr
    code: str


class AuthOut(BaseModel):
    token: str
    user: "UserOut"


class UserOut(BaseModel):
    id: str
    email: str
    name: str | None = None

    class Config:
        from_attributes = True


class ProjectIn(BaseModel):
    title: str | None = None


class ProjectOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DocumentOut(BaseModel):
    id: str
    filename: str
    kind: str
    size_bytes: int
    status: str
    summary: str

    class Config:
        from_attributes = True


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    run_id: str | None = None
    analysis_code: str | None = None
    analysis_output: str | None = None
    # Charts are stored as JSON text but travel to the client as real objects.
    chart: dict[str, Any] | None = None
    created_at: datetime

    @field_validator("chart", mode="before")
    @classmethod
    def _parse_chart(cls, value):
        if value is None or isinstance(value, dict):
            return value
        try:
            parsed = json.loads(value)
        except (TypeError, ValueError):
            return None
        return parsed if isinstance(parsed, dict) else None

    class Config:
        from_attributes = True


class ChatIn(BaseModel):
    message: str


class ArtifactOut(BaseModel):
    id: str
    title: str
    kind: str
    preview: str
    created_at: datetime

    class Config:
        from_attributes = True


AuthOut.model_rebuild()
