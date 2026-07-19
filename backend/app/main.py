"""Finance Copilot API entrypoint."""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import init_db
from .routers import artifacts, auth, chat, documents, projects, voice
from .services.ai import ai_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("finance_copilot")

app = FastAPI(title=settings.app_name, version="1.0.0")

_origins = {settings.frontend_origin, "http://localhost:5173", "http://127.0.0.1:5173"}
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(o for o in _origins if o),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(artifacts.router)
app.include_router(voice.router)


@app.on_event("startup")
def on_startup():
    init_db()
    # Resolve model ids against what this API key can actually reach, so a
    # renamed model surfaces in the logs instead of silently degrading to demo.
    ai_service.resolve_models()
    if ai_service.enabled:
        logger.info("AI mode: live")
    else:
        logger.warning(
            "AI mode: demo. Set OPENAI_API_KEY in .env to enable GPT-5.6, Codex, and voice."
        )
    if not settings.smtp_host:
        logger.warning("SMTP not configured. Login codes will print to this console.")


@app.get("/health")
def health():
    """Liveness plus the operational facts worth knowing at a glance."""
    return {
        "status": "ok",
        "ai_mode": "live" if ai_service.enabled else "demo",
        "models": {
            "reasoning": ai_service.model,
            "code": ai_service.code_model,
            "realtime": ai_service.realtime_model,
        },
        "models_resolved": ai_service.resolved,
        "email_mode": "smtp" if settings.smtp_host else "console",
        "last_ai_error": ai_service.last_error or None,
    }
