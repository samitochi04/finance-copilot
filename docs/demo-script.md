# Finance Copilot: 3-minute demo script (rewritten for judges)

The primary audience is OpenAI engineers who will look for: genuine Codex use,
non-trivial architecture, and a real problem solved. Lead with the engineering.
The UI is supporting evidence, not the story.

Total runtime: 3:00 hard limit. Judges stop watching at 3:00.

---

## Setup (do this before recording, 10 minutes)

- Fresh project. Upload Nexova_Technologies_Q3_2025_Sales_Report.csv (200 rows).
  Separately, prepare a second CSV with 500,000 rows (duplicate the Nexova file
  ~2500x with a script, or use any large dataset you have). Name it
  `enterprise_dataset_500k.csv`.
- Have three browser tabs open:
  - Tab 1: Finance Copilot at localhost:5173
  - Tab 2: VS Code showing `backend/app/services/agent.py` (lines 60-130, the
    agent loop) and `backend/app/services/sandbox.py` (the sandbox function)
  - Tab 3: `docs/architecture-diagram.png` full screen
- Have the backend logs open in a terminal visible in the second half of screen.
- Record at 1920x1080. Hide bookmarks. Browser zoom 110%.
- Record voiceover separately and sync to the cut points below.
- Keep the music at -24dB: it should not compete with the log lines being read.

Background music: search Pixabay Music for "cinematic ambient corporate minimal."
No attribution required. Keep it low; this is a technical demo, not a product ad.

---

## Scene 1: Open with the engineering problem, not the product (0:00 to 0:18)

**On screen (0:00 to 0:06):** Terminal showing backend startup. Highlight line:
`Models resolved: reasoning=gpt-5.5 code=gpt-5.1-codex realtime=gpt-realtime`

**VO:** "Language models hallucinate arithmetic. Ask GPT to add a column of
revenue figures and it gives you a confident wrong answer. Finance Copilot solves
this by never asking the model to add anything."

**On screen (0:06 to 0:18):** Split screen: left side shows the user typing
"What was total revenue for Q3?" and pressing send. Right side shows the
terminal logs in real time: the plan event, then the code event, then the
responses endpoint line:
`POST https://api.openai.com/v1/responses HTTP/1.1 200 OK`

**VO:** "Instead: GPT-5 plans the workflow. Codex writes a Python script. A
sandboxed subprocess runs it over every row of the real file. Only the verified
printed output flows back into the answer. Codex is called on the Responses
endpoint, the API purpose-built for it."

---

## Scene 2: Show the actual code, live (0:18 to 0:52)

**On screen (0:18 to 0:28):** Switch to Tab 2, VS Code. Show
`backend/app/services/agent.py`. Highlight these lines (have them visible and
zoom in):

```python
# Codex writes the arithmetic
code = ai_service.generate_analysis_code(request, context)

# Guarded sandbox: isolated subprocess, no network, timeout, memory cap
calc_output = run_analysis(code, context, data_files)

# Verified figures become the ground truth for the answer
for token in ai_service.stream_answer(request, context, calc_output, history):
    yield sse("answer_delta", {"text": token})
```

**VO:** "Here is the trust loop in three lines. Codex generates the script.
The sandbox runs it. The output, not the model's memory, becomes the source
of truth for the answer."

**On screen (0:28 to 0:40):** Show `backend/app/services/sandbox.py`. Highlight:

```python
result = subprocess.run(
    [sys.executable, "-I", "-S", prog_path, text_path, *copied],
    env={"PATH": "/usr/bin:/bin", "HOME": workdir},
    preexec_fn=_limits,   # CPU, memory, file size caps
    timeout=TIMEOUT_SECONDS,
)
```

**VO:** "The sandbox copies the real uploaded file into a temp directory,
runs the script with no network access and resource limits, and returns
exactly what was printed. Nothing more."

**On screen (0:40 to 0:52):** Switch back to Tab 1. Expand the code step in the
agent timeline. Show the generated Python in the collapsible block, then the
output below it. Scroll to show the same code block persisted under the answer.

**VO:** "The generated Python and its output stay in the chat history attached
to the answer. Every figure is traceable to code you can read, not a model that
guessed."

---

## Scene 3: Scale — 500,000 rows (0:52 to 1:12)

**On screen (0:52 to 1:00):** Upload enterprise_dataset_500k.csv. Show the
upload completing and the project renaming itself. Show the Insights dashboard
opening automatically with KPI cards populated.

**VO:** "The same architecture scales. This file has 500,000 rows. The digest
engine pre-computes totals for every period, region, and segment at upload
time, before any model call. The model never reads 500,000 rows. It reads a
pre-verified rollup."

**On screen (1:00 to 1:12):** Ask "What is the total revenue by region?" in
chat. Watch the agent timeline. When the calc step runs, show the terminal log:
the sandbox executes, reads all rows, prints exact figures. The answer appears
with the correct total.

**VO:** "Codex reads FILE[0] with csv.DictReader, iterates every row,
computes the sum. On 500,000 rows. The answer is exact. A language model
prompt-stuffing approach would see fewer than 1% of this data."

---

## Scene 4: Voice that acts, not just talks (1:12 to 1:42)

**On screen (1:12 to 1:18):** Switch back to the Nexova project. Click "Talk
to your analyst." The VoicePanel shows "Analyzing 1 document by voice." Show
the terminal: `POST /voice/session 200 OK`

**VO:** "The voice analyst is grounded in your documents. The backend mints
an ephemeral Realtime key with the extracted financial data injected into the
instructions. The API key never reaches the browser."

**On screen (1:18 to 1:32):** Speak (on camera or screen only):
"What was our worst performing region and why?"
Let the analyst answer out loud for 5-6 seconds. Show the transcript filling in
real time in the Transcript drawer.

**VO (over the answer playing):** "It answers from the real data, not a
generic training response. Every session is grounded to the uploaded file."

**On screen (1:32 to 1:42):** Speak: "Prepare a PDF report on regional
performance." Show the toast: "Working on it..." then "Document ready." Show
the file appear in Deliverables. Click and open it.

**VO:** "It does not just talk. It acts. It called the generate_document tool,
produced the report through the same generation pipeline as the buttons, and
confirmed it out loud."

---

## Scene 5: Architecture and the Codex depth story (1:42 to 2:20)

**On screen (1:42 to 1:58):** Full screen: `docs/architecture-diagram.png`.
Pan slowly from left (the user) through the agent box (GPT-5 + Codex + sandbox)
to the right (deliverables). Zoom in on the dashed green "verified figures"
feedback loop arrow.

**VO:** "Three model roles, each doing only what it is good at. GPT-5 plans
and writes. Codex computes. Realtime speaks. The green loop is the architecture
decision that makes the numbers trustworthy: computation happens outside the
model, and the result feeds back in."

**On screen (1:58 to 2:10):** Show `docs/analysis-pipeline.png`. Walk through
the five steps left to right, pointing at each node.

**VO:** "Every question: plan. Code. Sandbox. Verified output. Reason. The
model is never the calculator. It is the analyst who reads the calculator
output and explains what it means."

**On screen (2:10 to 2:20):** Back in Tab 2, scroll to the Codex prompt in
`ai.py`. Show the key lines:

```python
payload = {
    "model": model,
    "input": user,
    "max_output_tokens": 16000,
    "reasoning": {"effort": "low"},   # tokens for code, not thinking
}
```

**VO:** "Codex is called via the Responses endpoint with reasoning effort set
low, so the output budget goes to code rather than deliberation. The generated
script is compile-checked before it runs. If Codex still truncates, a robust
fallback script reads the full file and sums every numeric column."

---

## Scene 6: The four-format deliverable and close (2:20 to 3:00)

**On screen (2:20 to 2:34):** Click "Generate full pack" on the Nexova project.
Show the four files appear. Open the PDF. Show: cover page, statement tables,
chart. Scroll. Then quickly show the Excel model tabs (Cover, Key Metrics,
Revenue sheet).

**VO:** "One analysis. Four board-ready formats. PDF, Word, Excel model, CSV.
One call to Codex, one call to GPT-5 for the prose, four deterministic renders.
The cost of a full package is three model calls, not twelve."

**On screen (2:34 to 2:46):** Show the cost slide. A clean table:

| Step | Model | Calls |
|---|---|---|
| Plan the workflow | GPT-5 | 1 |
| Write analysis code | Codex | 1 |
| Run code (sandbox) | none | 0 |
| Write report + tables | GPT-5 | 1 |
| Render PDF, Word, Excel, CSV | none | 0 |

**VO:** "The sandbox is free. The renders are deterministic. The model budget
for a full board package is three calls. That is what makes this scale."

**On screen (2:46 to 3:00):** Return to the finished workspace. Show the
conversation with the analysis, the code block, and the four deliverables in
the panel. Hold on the Finance Copilot logo.

**VO:** "Finance Copilot. The model plans and writes. Codex computes. You
get numbers you can trust."

---

## Files to show during the video

These are the exact files and line ranges judges should see:

| Scene | File | What to highlight |
|---|---|---|
| 2 | `backend/app/services/agent.py` | Lines where Codex is called, sandbox runs, output feeds answer |
| 2 | `backend/app/services/sandbox.py` | subprocess.run with -I -S, preexec_fn limits, file copy |
| 2 | AgentTimeline in the UI | Code step expanded showing real generated Python |
| 5 | `backend/app/services/ai.py` | _responses_complete, max_output_tokens, reasoning effort |
| 5 | `docs/architecture-diagram.png` | Full screen, pan to trust loop |
| 5 | `docs/analysis-pipeline.png` | Five steps |

---

## What NOT to spend time on

- The login screen (5 seconds max, skip with voiceover)
- Switching themes on the dashboard (do it but say nothing about it)
- The "Generate full pack" button — show it working but do not explain the UI
- Any error or loading state
- The sidebar

Judges are evaluating: did Codex actually run? Is the architecture non-trivial?
Does the demo prove real data is processed? Answer all three by showing the
logs, the code, and the 500K row run. The UI is the wrapping paper.
