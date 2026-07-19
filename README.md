# Finance Copilot

An autonomous AI financial analyst that reads your documents, runs its own
calculations, explains its reasoning, and produces board ready reports. Built
for OpenAI Build Week 2026, Work and Productivity track.

Finance Copilot is not a chatbot with a finance prompt. It is a workspace where
a senior analyst persona plans a workflow, writes and executes Python to compute
exact figures, streams a live agent timeline, talks to you in real time voice,
and exports polished PDF and Word deliverables.

---

## Why this matters

Analysts spend hours pulling numbers out of 10 Ks, spreadsheets, and decks, then
recomputing ratios by hand and writing them up. Finance Copilot compresses that
loop. You upload the raw documents, ask in plain language, and watch the work
happen: read, extract, generate code, calculate, verify, write. Every answer can
become an artifact you can send to a stakeholder.

---

## What it does

1. Passwordless email sign in. A six digit code, a 30 day session, a persistent
   account. No passwords to leak.
2. Document ingestion for PDF, XLSX, CSV, and PPTX, with text and table
   extraction on upload and a one line AI summary per file.
3. An agentic analysis loop that plans steps, generates a Python analysis script
   with the code model, runs it in an isolated subprocess, and streams a verified
   answer token by token.
4. A live agent timeline so the user sees the workflow, not a spinner. Code and
   calculation steps expand to show the generated Python and its output, and that
   analysis code stays attached to the answer in the chat history, so the
   arithmetic behind any figure remains auditable long after the run.
5. Real time voice, grounded in your documents. Talk to the analyst over WebRTC
   with low latency. The session is minted with the active project's extracted
   financial data injected into the analyst's instructions, so it answers
   questions about an attached file out loud instead of asking you to attach it.
6. One click deliverables in four board ready formats from the same analysis:
   an executive PDF report (cover page, running header and footer, financial
   statement tables, native vector chart), an editable Word memo, an Excel
   financial model (cover, key metrics, and one styled sheet per statement), and
   a CSV of the computed tables. A single "Generate full pack" action produces
   all four from one analysis, and the analyst reminds you which complementary
   formats it can still prepare.
7. Documents on request, in chat or by voice, and scopeable. Ask "prepare a
   sales report for Germany" by typing or out loud and it filters the data to
   matching rows, computes the exact subset, and produces the files, then
   notifies you when they are ready.
8. A live Insights dashboard for every uploaded file, built in the background: a
   mini business intelligence view with KPI cards, filter chips, breakdown and
   trend charts that recompute in the browser, a theme picker, CSV and Excel
   export, and hover to quote any figure straight into the conversation.
9. A complete analytical digest computed at ingestion (all rows, every period,
   region, and segment) so the analyst never misses part of a multi period file,
   with exact math running in the sandbox over the full source data at any size.

---

## How GPT-5.6 and Codex are used

GPT-5.6 (reasoning model) handles everything language: planning the workflow
into visible steps, interpreting extracted financial data, writing the analyst
answer, summarizing documents, and drafting the report and memo prose. It runs
in a streaming mode so answers appear as they are generated.

Codex (code model) handles everything exact: given a request and the extracted
document text, it writes a self contained Python script that computes the
metrics. The script runs in a guarded subprocess and its printed output is fed
back to the reasoning model as verified ground truth. This is the core idea: the
model does not guess at arithmetic, it writes code and runs it.

Realtime model powers the voice analyst. The backend mints a short lived
ephemeral key so the browser connects directly to the Realtime endpoint over
WebRTC without ever seeing the main API key.

All three model names are environment variables (OPENAI_MODEL, OPENAI_CODE_MODEL,
OPENAI_REALTIME_MODEL), so you can point them at whatever model string your
account exposes without touching code.

### Where Codex accelerated building this

Codex was used throughout development to:

- Scaffold the FastAPI routers and SQLAlchemy models from the data model sketch.
- Write the multi format extraction service (PDF tables, XLSX sheets, CSV stats,
  PPTX slides) with defensive error handling.
- Build the SSE agent stream and the matching client side SSE over POST parser.
- Generate the DOCX and PDF builders that map the design system tokens to
  ReportLab and python docx styles.
- Produce the WebRTC handshake for the realtime voice panel.

Important engineering decisions that were made deliberately (not delegated): the
plan, generate, execute, verify agent loop; running generated code in a separate
process with a timeout rather than in the API process; feeding verified
calculation output back into the reasoning prompt so answers are grounded; and
minting ephemeral realtime keys so the browser never holds the API key.

---

## Architecture

Finance Copilot is a React front end, a FastAPI back end, Postgres, and three
OpenAI model roles. The diagram below shows the whole system: how a request
flows from the browser to the server and back, where GPT-5.6 reasons, where
Codex computes, and where the realtime model speaks.

![System architecture](docs/architecture-diagram.png)

The browser talks to the backend three ways: REST for auth, projects, documents,
and artifacts; Server Sent Events over POST for the streaming agent timeline and
token by token answer; and WebRTC straight to the OpenAI Realtime endpoint for
voice, using a short lived key the backend mints.

```
Browser (React, Vite, Tailwind)
  |  REST for auth, projects, documents, artifacts, insights
  |  SSE over POST for the streaming agent (plan, code, calc, answer)
  |  WebRTC direct to OpenAI Realtime (ephemeral key)
  v
FastAPI backend
  routers/   auth, projects, documents, chat, artifacts, voice
  services/  ai (GPT-5.6 + Codex prompts), agent (workflow + SSE),
             sandbox (guarded exec), extraction, insights (digest +
             dashboard feed), generation (analyze once, render many),
             documents (PDF/DOCX/XLSX/CSV builders)
  |
  v
PostgreSQL   users, login_codes, projects, documents, messages,
             analysis_runs, agent_steps, artifacts
```

### The analysis pipeline: how Codex is used in depth

This is where the product earns trust, and where GPT-5.6 and Codex are
indispensable rather than decorative. A language model that adds numbers in its
head is confidently wrong sooner or later. Finance Copilot never asks it to.
GPT-5.6 plans and reasons; Codex writes the arithmetic as a Python script; a
guarded sandbox runs that script over every row of the real file; and only the
computed, printed result flows back into the answer.

![Analysis pipeline](docs/analysis-pipeline.png)

Concretely, one question moves through five phases, each visible in the agent
timeline: plan (GPT-5.6), write analysis code (Codex), run in the sandbox over
the full source file, collect the verified figures, and reason from them
(GPT-5.6 writes the answer, the statement tables, and the report prose). The
sandbox reads the actual uploaded file, so exact math scales past thousands of
rows rather than being limited to what fits in a prompt. A complete digest
computed at ingestion (every row, period, region, and segment) is placed in
front of the model first, so nothing is missed even in a large multi period
file.

### Voice architecture

The voice analyst is grounded and can act. The backend mints an ephemeral
Realtime key with the project's extracted financial data injected into the
analyst instructions and a generate_document tool declared, then the browser
opens a direct WebRTC connection for low latency audio. When the analyst calls
the tool mid conversation, the browser produces the deliverable through the same
generation service the buttons use and hands the result back so the analyst can
confirm it out loud. The API key never reaches the browser.

![Voice architecture](docs/voice-architecture.png)

Everything runs with one command through Docker Compose: Postgres, the FastAPI
backend, and the Vite frontend.

---

## Running it

Prerequisites: Docker and Docker Compose.

```bash
cp .env.example .env
# optional: add OPENAI_API_KEY and SMTP_* for full functionality
docker compose up --build
```

Then open http://localhost:5173.

Sign in with any email. If SMTP is not configured, the verification code is
printed to the backend logs:

```bash
docker compose logs -f backend
# look for: [dev] Login code for you@example.com: 123456
```

The app is fully usable in demo mode with no OpenAI key: reasoning falls back to
a deterministic mock that is grounded in your real uploaded text, so you can walk
through the entire product. Add OPENAI_API_KEY to enable live GPT-5.6 and Codex,
and voice.

### Running without Docker

Backend:
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg2://finance:finance@localhost:5432/finance_copilot
uvicorn app.main:app --reload
```

Frontend:
```bash
cd frontend
npm install
npm run dev
```

---

## Deploying on Coolify

A Coolify ready compose file is included at `docker-compose.coolify.yml`. It runs
the same three services, but only the frontend is public: it serves the built
app and reverse proxies `/api` to the backend over Coolify's internal network,
so the API and database never get a public URL.

Steps:

1. In Coolify, create a new resource, choose Docker Compose, and point it at this
   repository. Set the compose file path to `docker-compose.coolify.yml`.
2. In the Environment Variables tab, set `OPENAI_API_KEY` and `SECRET_KEY` (use
   `openssl rand -hex 32` for the latter). Optionally set the model names
   (`OPENAI_MODEL`, `OPENAI_CODE_MODEL`, `OPENAI_REALTIME_MODEL`) and the SMTP
   variables. You do not need to set the database password: Coolify generates it
   through the `SERVICE_PASSWORD_DB` magic variable and injects it into both the
   database and the backend consistently.
3. Set the domain for the frontend service in the UI, or let Coolify assign a
   wildcard subdomain. The `SERVICE_FQDN_FRONTEND_80` line in the compose file
   tells Coolify to route your domain to the frontend on port 80 and to generate
   the Traefik labels automatically.
4. Deploy. Coolify respects the `depends_on` and healthcheck directives, so the
   backend waits for a healthy database and the frontend waits for the backend.
   The `pgdata` and `filedata` volumes persist across redeploys, so accounts,
   projects, uploads, and generated documents survive updates.

Notes for a smooth first deploy:

- The frontend calls the API at the relative path `/api`, so it is always same
  origin with the app. There is no build time API URL to configure.
- The agent streams over SSE; the bundled nginx config disables proxy buffering
  on `/api/`, so the live timeline arrives token by token in production.
- Uploads default to a 40 MB limit (`MAX_UPLOAD_MB`); the nginx config already
  allows a 50 MB request body to match.
- To expose the backend directly for debugging, add a `SERVICE_FQDN_BACKEND_8000`
  variable to the backend service. It is intentionally left internal by default.

---

## Testing instructions for judges

1. Start with `docker compose up --build` and open http://localhost:5173.
2. Sign in with any email, read the code from `docker compose logs backend`.
3. Upload a financial CSV, XLSX, or PDF in the right panel. The sample file
   `sample_data/Nexova_Technologies_Q3_2025_Sales_Report.csv` works well and the
   conversation names itself from the file.
4. Ask "Analyze this company like a financial analyst" and watch the agent
   timeline. Expand the code step, then note the same analysis code stays under
   the answer in the chat for auditing.
5. Open Insights in the header. Filter by region or segment and watch the KPIs
   and charts ease into their new values. Quote a figure into the chat.
6. Ask, by typing or by voice, "prepare a sales report for Germany". One file is
   produced, named for its content, and a toast announces it. Download it from
   Deliverables.
7. Click Talk to your analyst (needs an OPENAI_API_KEY) and ask a question aloud;
   open Transcript in the header to read the conversation back.
8. Try "Generate full pack" for the four format bundle from a single analysis.

No account is required beyond the email code. Everything persists in Postgres.

---

## Product decisions

- Content first, calm interface. The design follows the Finance Copilot system:
  near monochrome, one restrained green accent, generous whitespace, subtle
  motion. The chat avoids bubble clutter so analysis stays the focus.
- Transparency over magic. The agent timeline and expandable code exist so the
  user trusts the numbers. Verified calculations are shown, not hidden.
- Every output is an artifact. Answers can always be turned into a document.
- Graceful degradation. Missing OpenAI key means demo mode, missing SMTP means
  console codes. The product is always runnable.

---

## Project layout

```
finance-copilot/
  backend/         FastAPI app, services, tests, Dockerfile
  frontend/        React + Vite + Tailwind app, nginx.conf, Dockerfile
  docs/            Architecture diagrams (system, voice, analysis pipeline),
                   demo script, feature roadmap
  assets/          Finance Copilot logo variants
  sample_data/     Example financial files to try
  docker-compose.yml           local dev stack
  docker-compose.prod.yml      self hosted production stack (nginx + api + db)
  docker-compose.coolify.yml   Coolify deployment
  .env.example
```

## Security notes

Passwordless auth with hashed, single use, expiring codes and rate limited
attempts. Stateless JWT sessions. The generated code runs in a subprocess with a
wall clock timeout. For untrusted production execution, move that step into a
locked down container (seccomp, no network, read only filesystem, CPU and memory
limits). Uploads are size limited and type checked.
