"""Conversation endpoint that streams the full agent workflow over SSE.

The client posts a message, we persist it, then stream:
  run_started, plan, step_update, code, calc, answer_start, answer_delta, answer_done
This drives both the live agent timeline and the token by token answer.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..deps import get_current_user
from ..models import Message, Project, User
from ..schemas import ChatIn
from ..services.agent import run_agent

router = APIRouter(prefix="/projects/{project_id}/chat", tags=["chat"])


@router.post("")
def chat(
    project_id: str,
    payload: ChatIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")

    db.add(Message(project_id=project_id, role="user", content=payload.message))
    if project.title == "Untitled analysis":
        from ..services.generation import smart_project_name

        project.title = smart_project_name(project, fallback=payload.message) or payload.message[:60]
    db.commit()

    def event_stream():
        # A dedicated session keeps the streaming generator independent of the
        # request scoped session, which closes when the handler returns.
        stream_db = SessionLocal()
        try:
            yield from run_agent(stream_db, project_id, payload.message)
        finally:
            stream_db.close()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
