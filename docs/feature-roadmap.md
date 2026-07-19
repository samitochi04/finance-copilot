# Finance Copilot: how to win the $100K

The competition rewards the entry that makes a judge think: "this is exactly how
Codex and GPT-5 should be used to solve a real problem." With 50k+ entrants, a
polished clone of a finance chatbot does not break the ceiling. A trustworthy,
voice driven, self verifying analyst that hands you a board ready package does.

## The winning thesis (say this in one line)

Finance Copilot is the first AI analyst you can trust with a number, because it
computes every figure with Codex in a sandbox, cites each one back to the exact
source cell or page, and delivers the whole reporting package in four formats
and by voice. It does not guess at arithmetic; it does the work.

That single sentence hits all four judging axes: Technical (sandboxed code
execution, provenance), Design (board ready output, live timeline), Impact
(replaces hours of analyst grunt work), Idea (verifiable AI for a domain where
a wrong number is a fireable mistake).

---

## Tier 0: shipped (lead your demo with these)

- **Voice analyst grounded in your files.** The Realtime session is minted with
  the active project's extracted financial data injected into its instructions.
  Upload a statement, press talk, ask "what drove the margin change?" and it
  answers out loud from the real numbers.
- **Voice that acts, not just talks.** The analyst can call a generate_document
  tool mid conversation. Say "prepare a sales report pack for Germany" and it
  filters the data, computes the figures, and produces the files while you keep
  talking. Trophy feature 1, shipped.
- **Voice transcript.** Every turn is captured from the data channel into a
  collapsible, copyable transcript so a colleague can pick up the conversation.
- **One analysis, four board ready formats.** PDF report, editable Word memo,
  Excel financial model, and CSV, produced from a single analysis (one draft,
  one table extraction, one chart), so a full pack is fast and consistent rather
  than four separate runs. One "Generate full pack" button, one summary message.
- **Scoped deliverables.** "Just for Germany", "for North America", or "for Q3"
  filters the data to matching rows, computes an exact subset digest, and labels
  the output, in chat, by voice, or from the buttons.
- **Complete data digest, so nothing is missed.** Every upload is rolled up at
  ingestion (all rows, all periods, every region and segment) and that digest is
  put in front of the model first, which fixed the bug where only the first month
  of a multi month file was analyzed. Exact math runs in the sandbox over the
  full source file, so it scales past thousands of rows.
- **Live Insights dashboard per file.** A mini business intelligence view built
  in the background at upload: KPI cards, filter chips, breakdown and trend
  charts that recompute in the browser, a theme picker, CSV and Excel export, and
  hover to quote any figure straight into the conversation.
- **Markdown chat.** The analyst's replies render as real headings, bold,
  bullets, and tables instead of raw markdown.
- **Completion notifications.** Toasts announce when a document finishes, whether
  it was made from a button, in chat, or by voice.
- **Statement grade reports.** Output follows the structure of a public company's
  quarterly shareholder letter plus financial statements, with real tables in
  every format.

---

## Tier 1: the three trophy features to build this week

These are the "WOW" moments. Each is demoable in under a minute and shows off a
specific OpenAI capability.

1. **Voice driven agent actions ("talk to your data, watch it act").**
   - What: give the Realtime session function calling tools that trigger the
     existing backend: run a calculation, extract a chart, generate the full
     pack. You say "build the Q3 board package" and a PDF, Excel, and deck appear
     while you keep talking.
   - Why it wins: it fuses Realtime voice with agentic tool use. Judges rarely
     see voice that actually does work rather than just chats.
   - OpenAI tool shown off: Realtime API function calling plus your sandbox.
   - Effort: medium. Wire a tool schema into the session and a data channel
     handler in `VoicePanel.jsx` that calls your REST endpoints.
   - Demo moment: hands free, a report pops out mid sentence.

2. **Cite every figure to the source ("provenance mode").**
   - What: every number in the report carries a citation back to the exact row,
     cell, or PDF page it came from. Hover a figure, see its origin. Codex is
     asked to emit provenance alongside each computed value.
   - Why it wins: it solves the number one finance objection to AI, "where did
     this come from?" It turns "trust me" into "verify me." This is the single
     most credible feature for a finance judge.
   - OpenAI tool shown off: Codex structured output plus GPT-5 reasoning.
   - Effort: medium. Have the code model print `value | source` pairs; thread the
     source string into the table cell as a footnote or tooltip.
   - Demo moment: click a scary looking number, watch it point at page 12.

3. **One prompt, fully autonomous board package (add PPTX).**
   - What: "Analyze this and prepare everything for the board." It plans,
     computes, charts, writes, and emits the PDF, Word, Excel, CSV, and a
     PowerPoint investor deck, fully autonomous, with the live timeline visible
     the whole time.
   - Why it wins: it is the clearest possible statement of "agentic." The timeline
     is your proof of work; the five files are your proof of value.
   - OpenAI tool shown off: multi step agent orchestration end to end.
   - Effort: low to medium. You already generate four formats; add a `pptx`
     generator (you already parse pptx, so the toolchain is present) and a single
     autonomous entry point.
   - Demo moment: one sentence in, five polished files out.

---

## Tier 2: high impact extensions (pick two or three)

- **Multi document consolidation and trending.** Drop in four quarters of
  statements, even with mismatched line item labels, and it aligns them into one
  trended, multi period model (exactly the shape of a real public company
  workbook). Codex writes the alignment logic; the reasoning model maps synonyms
  ("Cost of revenues" vs "COGS"). Impact: this is a genuine analyst task that
  takes hours by hand.
- **Forensic anomaly mode.** Codex runs standard red flag checks (period over
  period jumps, margin outliers, round number clustering, Benford's law on the
  digit distribution) and flags suspicious figures with an explanation. Auditor
  grade, and almost nobody else will build it.
- **Scenario and variance modeling by voice or chat.** "What if churn rises two
  points?" It rewrites the model, reruns Codex, and updates the Excel and chart
  live. Natural language financial modeling.
- **Vision extraction for scanned statements and chart images.** GPT-5 vision
  reads a scanned table or a chart screenshot and pulls the numbers, closing the
  "scanned file needs OCR" gap already noted in the codebase.
- **Peer benchmarking with web search.** Pull comparable public company figures
  live and benchmark the uploaded company against them, with sources. Shows off
  the wider tool ecosystem and adds outside context an analyst would want.
- **Live formula Excel, not just values.** Emit a working model whose cells are
  real formulas the CFO can edit so the whole sheet recomputes. Elevates the
  output from "report" to "model" and matches how finance teams actually work.

---

## Tier 3: moonshots (mention as vision, build only if time remains)

- **Continuous monitoring and a morning brief.** Connect a recurring data source
  and get a scheduled brief with the deltas that matter, delivered as a styled
  artifact.
- **Earnings call prep.** Generate the tough analyst questions this data invites,
  plus suggested answers grounded in the numbers.
- **Narrative personas.** The same figures told three ways: as the confident CFO,
  the cautious auditor, and the skeptical short seller. One click, three lenses.
- **Assumptions and confidence ledger.** Every derived figure carries the
  assumption behind it and a confidence level, surfaced in an appendix, so the
  reader knows exactly what was inferred versus reported.

---

## Suggested three minute demo script

1. Upload the Nexova Q3 sales CSV. The one line summary appears.
2. Ask in chat: "Analyze this like a financial analyst." Let the timeline run so
   judges see plan, generate code, run calculation, verify, answer.
3. Press talk and ask by voice: "Which region carried the quarter, and why?" It
   answers out loud from the real numbers. This is the moment that proves the
   grounded voice fix.
4. Click "Generate full pack." Show the PDF cover and statement tables, then the
   Excel model with its per statement sheets.
5. Close on the thesis line: every number here was computed in a sandbox and can
   be traced to its source, delivered in four formats and by voice, in under a
   minute.

## One honest note for the write up

The `/health` endpoint reports which models actually resolved for the API key in
use. If the key does not expose a `gpt-5.6` string, the app resolves gracefully
to the best available model and keeps working. Say plainly in the submission
which models ran; judges reward honesty and the demo lands either way.
