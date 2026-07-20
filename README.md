# Finance Copilot

**Language models hallucinate arithmetic. Finance Copilot never asks one to add.**

Instead: GPT-5 plans the workflow and writes the narrative. Codex writes a Python script that computes the exact figures. A guarded sandbox runs that script over every row of your real file. Only the verified output flows back into the answer. Every number in every report is traceable to code you can read.

Built for OpenAI Build Week 2026, Work and Productivity track.

---

## The core idea

A typical "AI analyst" pastes your CSV into a prompt and asks the model to summarize it. The model reads a sample, guesses the totals, and presents them with false confidence.

Finance Copilot does something different:

```
User uploads a file
  → GPT-5 plans the workflow (visible step by step)
  → Codex writes a Python analysis script
  → A sandbox runs it over every row of the real file
  → Printed output (exact figures) feeds back as ground truth
  → GPT-5 reasons from those figures, writes the answer and report
```

The model is never asked to do arithmetic. Codex does it. This is why Finance Copilot can handle 500,000 row files with exact figures, while a prompt-stuffing approach would miss two thirds of the data and fabricate the rest.

---

## What it does

1. **Passwordless auth.** Six digit email code, 30 day JWT session, no passwords.
2. **Document ingestion.** PDF, XLSX, CSV, PPTX. Text and table extraction, AI summary, and a complete analytics digest (all rows, every period and region) computed at upload so nothing is ever missed.
3. **The agent loop.** Plan → Codex writes code → sandbox executes over full data → verified figures → GPT-5 answers. Streams live, step by step.
4. **Auditable code in chat.** The analysis script and its output stay attached to every answer in chat history. Any figure is traceable to the code that produced it, not a model guess.
5. **Real time voice, grounded.** The voice session is minted with your extracted financial data injected into the analyst instructions. It answers questions about your file out loud. It can generate documents mid-conversation via a tool call.
6. **Four board-ready deliverables from one analysis.** PDF (shareholder letter style, statement tables, chart), Word memo, Excel model (cover, key metrics, one sheet per statement), CSV. One analysis, four renders, one cost.
7. **Scoped deliverables.** "Prepare a report for Germany" filters the data to matching rows, computes the exact subset, and produces a named file. Works in chat and by voice.
8. **Live Insights dashboard.** KPIs, trend charts, filter chips, theme picker, quote to chat. Built in the background at upload, instant to open.
9. **Voice transcript.** Every turn is persisted and readable in the Transcript panel, for you or a colleague to follow.

---

## How GPT-5 and Codex are used

### GPT-5 (reasoning model)
Plans the visible agent workflow. Interprets the Codex output. Writes the analyst narrative, report prose, and document summaries. Runs in streaming mode so answers appear as they are generated. Handles the voice analyst instructions (grounding, document context injection).

### Codex (code model)
Given a user request and the document context, Codex writes a self-contained Python script using only the standard library. That script runs in an isolated subprocess and reads the actual uploaded file row by row. Its printed output becomes the ground truth for the GPT-5 answer. Codex is called via the `/v1/responses` endpoint (not chat completions), with `reasoning.effort: low` to prioritize output tokens for code rather than thinking. The generated script is compile-checked before execution; if truncated, a robust fallback script runs instead.

### Realtime model
Powers the voice analyst over WebRTC. The backend mints a short-lived ephemeral key. The browser connects directly to the Realtime endpoint. The API key never reaches the browser.

All three model names are environment variables, pointing at whatever your key exposes.

```
OPENAI_MODEL          → GPT-5 (reasoning and writing)
OPENAI_CODE_MODEL     → Codex (Python analysis scripts)
OPENAI_REALTIME_MODEL → Realtime (voice)
```

### Where Codex was used to build Finance Copilot

Codex generated the first working versions of:
- The FastAPI routers and SQLAlchemy models from a data model sketch.
- The multi-format extraction service (PDF tables, XLSX sheets, CSV stats, PPTX slides).
- The SSE agent stream and the matching client-side SSE parser.
- The DOCX and PDF builders mapping design tokens to ReportLab and python-docx styles.
- The WebRTC handshake for the voice panel.
- The additive database migration that adds nullable columns without Alembic.
- The insights digest engine (auto-detect value field, date field, group by every dimension).

Architecture decisions made deliberately and not delegated: the plan-generate-execute-verify loop; running generated code in a separate process with timeouts rather than in the API process; feeding verified calculation output back as ground truth; minting ephemeral realtime keys.

---

## Architecture

![System architecture](docs/architecture-diagram.png)

```
Browser (React, Vite, Tailwind)
  |  REST        auth, projects, documents, artifacts, insights
  |  SSE         streaming agent timeline and token-by-token answer
  |  WebRTC      direct to OpenAI Realtime (ephemeral key only)
  v
FastAPI backend
  routers/   auth, projects, documents, chat, artifacts, voice
  services/  ai          → three model roles, Responses API fallback
             agent       → SSE workflow orchestration
             sandbox     → guarded subprocess execution
             extraction  → PDF/XLSX/CSV/PPTX text and table extraction
             insights    → pre-computed digest for 500K+ row files
             generation  → analyze once, render PDF/DOCX/XLSX/CSV
  v
PostgreSQL   users, login_codes, projects, documents, messages,
             analysis_runs, agent_steps, artifacts
```

### The trust loop: how Codex produces verified figures

![Analysis pipeline](docs/analysis-pipeline.png)

One question moves through five phases, all visible in the agent timeline:

1. **Plan** — GPT-5 builds the visible step list.
2. **Write code** — Codex writes a Python script. Standard library only. No network.
3. **Run in sandbox** — Isolated subprocess, timeout, memory cap, reads the real file.
4. **Verified output** — Printed figures from the code. Exact. Ground truth.
5. **Reason** — GPT-5 writes the answer from the verified figures. Never from memory.

The sandbox copies the real uploaded file into the temp directory and exposes it as `FILES[0]`. The generated code reads it with `csv.DictReader`, not from a text excerpt. This is why exact math scales past 500,000 rows.

### Voice architecture

![Voice architecture](docs/voice-architecture.png)

The backend mints an ephemeral Realtime key with the project's financial data injected into the instructions and a `generate_document` tool declared. The browser connects directly over WebRTC. When the analyst calls the tool mid-conversation, the browser calls the same generation API the buttons use and returns the result so the analyst confirms out loud.

---

## Running it

Prerequisites: Docker and Docker Compose.

```bash
cp .env.example .env
# Set OPENAI_API_KEY for live models. Leave blank for demo mode.
docker compose up --build
```

Open http://localhost:5173. Sign in with any email. If SMTP is not configured, the code prints to logs:

```bash
docker compose logs -f backend
# [dev] Login code for you@example.com: 123456
```

Demo mode works without an API key: the agent runs mock code that reads your real uploaded file and computes real column totals, so the full product is walkable.

### Without Docker

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg2://finance:finance@localhost:5432/finance_copilot
uvicorn app.main:app --reload

# Frontend
cd frontend && npm install && npm run dev
```

---

## Deploying on Coolify

A Coolify-ready compose file is at `docker-compose.coolify.yml`. Only the frontend is public; it proxies `/api` to the internal backend.

1. New resource → Docker Compose → set compose file to `docker-compose.coolify.yml`.
2. Set `OPENAI_API_KEY` and `SECRET_KEY` (`openssl rand -hex 32`). Optionally set model names and SMTP vars. Postgres password is auto-generated via `SERVICE_PASSWORD_DB`.
3. Set your domain or let Coolify assign one. `SERVICE_FQDN_FRONTEND_80` handles routing and Traefik labels.
4. Deploy. `depends_on` and healthchecks ensure correct startup order. Volumes persist across redeploys.

Notes: no build-time API URL needed (relative `/api`). nginx disables SSE buffering. 40 MB upload limit (`MAX_UPLOAD_MB`).

---

## Testing instructions for judges

```bash
docker compose up --build
# Open http://localhost:5173
```

1. Sign in with any email. Read code from `docker compose logs backend`.
2. Upload `sample_data/Nexova_Technologies_Q3_2025_Sales_Report.csv`. The project names itself.
3. Ask **"Analyze this company like a financial analyst"**. Watch the agent timeline. Expand the Codex step — see the generated Python. The same code stays in the chat below the answer.
4. Open **Insights** in the header. Filter by Region. Watch KPIs ease to new values. Quote a figure into the chat.
5. Type **"create a markdown report for Nexova"**. The full report appears inline in the chat.
6. Type **"prepare a PDF report for Germany"**. One named file appears in Deliverables. No duplicate messages.
7. Click **Talk to your analyst** (requires `OPENAI_API_KEY`). Ask a question aloud. Open **Transcript** to read the conversation back.
8. Click **Generate full pack** — four formats from one analysis.

---

## Project layout

```
finance-copilot/
  backend/
    app/
      routers/    auth, chat, projects, documents, artifacts, voice
      services/   ai, agent, sandbox, extraction, insights,
                  generation, documents
      models.py   SQLAlchemy models
      schemas.py  Pydantic response shapes
    tests/        25 passing tests
    Dockerfile
  frontend/
    src/
      components/ Conversation, AgentTimeline, CodeBlock, InsightsDashboard,
                  VoicePanel, TranscriptDrawer, ArtifactBar, Toaster, ...
      pages/      Workspace.jsx
      lib/        api.js (SSE stream + REST)
    nginx.conf
    Dockerfile
  docs/           architecture-diagram.png, voice-architecture.png,
                  analysis-pipeline.png, demo-script.md
  sample_data/    Nexova_Technologies_Q3_2025_Sales_Report.csv
  docker-compose.yml
  docker-compose.coolify.yml
  .env.example
```

## Security

Hashed single-use expiring codes, rate-limited auth attempts, stateless JWT. Generated code runs in a subprocess with CPU, memory, and file size limits. Uploads are size-limited and type-checked. The API key never reaches the browser.
