"""Real-time voice: mint a short lived Realtime session for the browser.

The browser never sees the main API key. It requests an ephemeral client secret
here, then opens a WebRTC connection straight to the OpenAI Realtime endpoint
for low latency spoken conversation.

Crucially, the voice analyst is grounded in the user's actual documents. When a
project id is supplied, we load that project's extracted document text, the per
document summaries, and the recent conversation, and inject them into the
session instructions. Without this the voice model has no data in front of it
and keeps asking the user to attach a file that is already uploaded. With it,
the analyst can answer questions about the numbers out loud, immediately.

The Realtime API has shipped in two shapes: a beta flow (POST /realtime/sessions
with an OpenAI-Beta header, answering SDP at /realtime) and a GA flow (POST
/realtime/client_secrets, answering SDP at /realtime/calls). Rather than betting
on one, we try GA first and fall back to beta, then hand the browser a
normalized payload including the exact SDP URL to use. That keeps voice working
across the API transition instead of failing with an opaque 502.
"""
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Document, Message, Project, User
from ..services.ai import ai_service

logger = logging.getLogger("finance_copilot.voice")

router = APIRouter(prefix="/voice", tags=["voice"])

BASE_INSTRUCTIONS = (
    "You are the Finance Copilot voice analyst, a senior financial coworker. Speak "
    "calmly and concisely. Give short spoken answers and offer to open a full report "
    "or run a deeper analysis in the workspace when a topic gets involved. Never "
    "invent figures; reason only from the data provided to you. Do not use an em dash."
)

# How much extracted document text to inject into a spoken session. Enough for
# the analyst to reason about the numbers, bounded so the session stays light.
MAX_DOC_CHARS = 9000

GA_URL = "https://api.openai.com/v1/realtime/client_secrets"
BETA_URL = "https://api.openai.com/v1/realtime/sessions"

# The voice analyst can act, not just talk: this tool lets it produce a
# deliverable mid conversation. The browser handles the function call and posts
# to the artifacts endpoint, so a report can appear while the user keeps talking.
GENERATE_TOOL = {
    "type": "function",
    "name": "generate_document",
    "description": (
        "Generate a financial deliverable from the current analysis and add it to "
        "the workspace. Call this at most once per request, with every format the "
        "user asked for in the kinds array. If the user asks for one document (for "
        "example 'a sales report'), produce exactly that one format, not a pack. "
        "Only use all four formats when the user explicitly asks for a pack, "
        "package, or everything. Include a scope for a filtered document such as a "
        "single country, region, or period."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "kinds": {
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": ["report_pdf", "memo_docx", "model_xlsx", "data_csv"],
                },
                "description": (
                    "Only the formats explicitly requested. A single report is "
                    "['report_pdf']. Use all four only for an explicit pack request."
                ),
            },
            "scope": {
                "type": "string",
                "description": "Optional filter such as 'Germany' or 'Q3'. Omit for the whole dataset.",
            },
        },
        "required": ["kinds"],
    },
}
VOICE_TOOL_HINT = (
    " You can produce documents yourself with the generate_document tool. Call it "
    "at most once per request, and produce only the formats the user asked for: a "
    "single report unless they explicitly ask for a pack or multiple formats. Then "
    "tell them it is ready in Deliverables."
)


class VoiceSessionIn(BaseModel):
    project_id: str | None = None


def _build_instructions(db: Session, user: User, project_id: str | None) -> tuple[str, list[str]]:
    """Return (instructions, document_names) grounded in the project's data."""
    if not project_id:
        return (
            BASE_INSTRUCTIONS
            + " No document is loaded in this session yet. If the user asks about a "
            "specific file, let them know they can upload it in the workspace and you "
            "will analyze it.",
            [],
        )

    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        # Do not leak existence; just fall back to a generic grounded prompt.
        return (BASE_INSTRUCTIONS, [])

    docs = (
        db.query(Document)
        .filter(Document.project_id == project_id)
        .all()
    )
    ready = [d for d in docs if (d.extracted_text or "").strip()]
    doc_names = [d.filename for d in ready]

    if not ready:
        return (
            BASE_INSTRUCTIONS
            + " No readable document is attached to this analysis yet. Invite the user "
            "to upload a financial file and you will analyze it right away.",
            [],
        )

    # Build a compact but faithful context: summaries first, then the raw
    # extracted text up to a budget, so the highest signal content survives.
    summaries = "\n".join(
        f"- {d.filename}: {d.summary}" for d in ready if (d.summary or "").strip()
    )
    combined = "\n\n".join(
        f"### {d.filename}\n{d.extracted_text}" for d in ready
    )[:MAX_DOC_CHARS]

    recent = (
        db.query(Message)
        .filter(Message.project_id == project_id)
        .order_by(Message.created_at.desc())
        .limit(6)
        .all()
    )
    convo = "\n".join(
        f"{m.role.upper()}: {m.content[:300]}" for m in reversed(recent)
    )

    instructions = (
        BASE_INSTRUCTIONS
        + "\n\nYou already have the following documents in front of you, so never ask "
        "the user to attach them again. Analyze them directly and answer questions "
        "about their figures.\n\n"
        f"Documents attached: {', '.join(doc_names)}.\n\n"
        f"Document summaries:\n{summaries or 'None available.'}\n\n"
        f"Extracted financial data (your source of truth):\n{combined}\n\n"
    )
    if convo.strip():
        instructions += f"Recent conversation for continuity:\n{convo}\n"
    return instructions, doc_names


@router.post("/session")
async def create_realtime_session(
    payload: VoiceSessionIn | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not settings.openai_api_key:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Voice needs OPENAI_API_KEY. Text and analysis work in demo mode without it.",
        )

    project_id = payload.project_id if payload else None
    instructions, doc_names = _build_instructions(db, user, project_id)
    if project_id:
        instructions += VOICE_TOOL_HINT

    model = ai_service.realtime_model
    auth = {"Authorization": f"Bearer {settings.openai_api_key}", "Content-Type": "application/json"}
    tools = [GENERATE_TOOL] if project_id else []
    errors: list[str] = []

    async with httpx.AsyncClient(timeout=20) as client:
        # 1. GA flow.
        try:
            resp = await client.post(
                GA_URL,
                headers=auth,
                json={
                    "session": {
                        "type": "realtime",
                        "model": model,
                        "instructions": instructions,
                        "tools": tools,
                        "audio": {
                            "input": {"transcription": {"model": "whisper-1"}},
                            "output": {"voice": settings.openai_voice},
                        },
                    }
                },
            )
            if resp.status_code < 400:
                data = resp.json()
                secret = data.get("value") or (data.get("client_secret") or {}).get("value")
                if secret:
                    return {
                        "client_secret": secret,
                        "model": model,
                        "webrtc_url": "https://api.openai.com/v1/realtime/calls",
                        "expires_at": data.get("expires_at"),
                        "flow": "ga",
                        "grounded_documents": doc_names,
                        "project_id": project_id,
                    }
            errors.append(f"ga {resp.status_code}: {resp.text[:160]}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"ga error: {exc}")

        # 2. Beta flow.
        try:
            resp = await client.post(
                BETA_URL,
                headers={**auth, "OpenAI-Beta": "realtime=v1"},
                json={
                    "model": model,
                    "voice": settings.openai_voice,
                    "instructions": instructions,
                    "tools": tools,
                    "input_audio_transcription": {"model": "whisper-1"},
                },
            )
            if resp.status_code < 400:
                data = resp.json()
                secret = (data.get("client_secret") or {}).get("value")
                if secret:
                    return {
                        "client_secret": secret,
                        "model": data.get("model", model),
                        "webrtc_url": "https://api.openai.com/v1/realtime",
                        "expires_at": (data.get("client_secret") or {}).get("expires_at"),
                        "flow": "beta",
                        "grounded_documents": doc_names,
                        "project_id": project_id,
                    }
            errors.append(f"beta {resp.status_code}: {resp.text[:160]}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"beta error: {exc}")

    logger.error("Realtime session failed. %s", " | ".join(errors))
    raise HTTPException(
        status.HTTP_502_BAD_GATEWAY,
        f"Could not start a voice session with model '{model}'. {errors[-1] if errors else ''}",
    )
