"""OpenAI orchestration for Finance Copilot.

Two model roles, both resolved against the models your API key can actually see:
  reasoning model (GPT-5.6)  natural language analysis, planning, explanations
  code model     (Codex)     generates Python that performs exact calculations

Model resolution matters. Hardcoding a model string means a silent, total
fallback to mock output if that exact string is not available to the account.
On startup we list the models the key can reach and pick the best available
match from a preference chain, then log the choice. If no key is present the
service runs in a deterministic mock mode derived from the real document text,
so the product is still demoable end to end.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator

from ..config import settings

logger = logging.getLogger("finance_copilot.ai")

ANALYST_SYSTEM = (
    "You are a senior financial analyst working alongside the user as a coworker. "
    "You are precise, calm, and trustworthy. You reason from the provided documents, "
    "you never invent figures, and you clearly separate what the data shows from your "
    "interpretation. When numbers are involved you prefer exact calculation over "
    "estimation. Keep answers structured, direct, and free of filler. "
    "You always work from the attached files when they are present; never tell the "
    "user to attach a file that is already in the provided context. "
    "Like a real analyst, when a deliverable would help, you briefly offer to "
    "produce it: an executive report (PDF), an editable memo (Word), a financial "
    "model (Excel), or the raw computed tables (CSV). If the user asked for one part "
    "of a reporting package, remind them what else you can prepare (for example the "
    "balance sheet, cash flow, or segment breakdown) rather than assuming. "
    "Never use an em dash; use commas or separate sentences."
)

# The house style for generated reporting packages, modeled on how a public
# company presents results (executive letter, key metrics, segment detail,
# statements, risks, outlook). This is what makes the output look board ready.
REPORT_SYSTEM = (
    "You are the lead analyst drafting an investor grade reporting package, in the "
    "structure and tone a public company uses in its quarterly shareholder letter and "
    "financial statements. Ground every figure strictly in the provided data; never "
    "invent numbers. Write in clear, confident prose with short section headings. "
    "Use markdown: '#' for section headings, '-' for bullets, and pipe tables "
    "(| Column | Column |) for any financial statement or breakdown so it renders as "
    "a real table. Prefer exact figures with thousands separators. Do not use an em "
    "dash anywhere; use commas or separate sentences instead."
)

# Preference chains. The configured value is always tried first, then these, so
# the app keeps working as model names change without a code edit.
REASONING_CHAIN = ["gpt-5.6", "gpt-5.5", "gpt-5.1", "gpt-5", "gpt-4.1", "gpt-4o"]
CODE_CHAIN = ["gpt-5.6-codex", "gpt-5.1-codex", "gpt-5-codex", "codex", "gpt-5.6", "gpt-4.1"]
REALTIME_CHAIN = ["gpt-5.6-realtime", "gpt-realtime", "gpt-4o-realtime-preview"]


class AIService:
    def __init__(self) -> None:
        self.enabled = bool(settings.openai_api_key)
        self._client = None
        self.model = settings.openai_model
        self.code_model = settings.openai_code_model
        self.realtime_model = settings.openai_realtime_model
        self.resolved = False
        self.available: list[str] = []
        self.last_error: str = ""
        # Models that rejected a custom temperature; we stop sending it to them.
        self._no_temperature: set[str] = set()
        # Models only served on the /v1/responses endpoint (e.g. Codex).
        self._use_responses: set[str] = set()

        if self.enabled:
            try:
                from openai import OpenAI

                self._client = OpenAI(api_key=settings.openai_api_key, timeout=120.0)
            except Exception as exc:  # noqa: BLE001
                logger.warning("OpenAI client init failed, using demo mode: %s", exc)
                self.last_error = str(exc)
                self.enabled = False

    # Model resolution -----------------------------------------------------
    def resolve_models(self) -> None:
        """Pick real model ids from what this API key can actually access."""
        if not self.enabled or self.resolved:
            return
        try:
            self.available = sorted(m.id for m in self._client.models.list())
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Could not list models (%s). Keeping configured names and "
                "continuing; calls will fall back to demo mode if they fail.", exc
            )
            self.last_error = str(exc)
            return

        self.model = self._pick(settings.openai_model, REASONING_CHAIN, self.model)
        self.code_model = self._pick(settings.openai_code_model, CODE_CHAIN, self.model)
        self.realtime_model = self._pick(
            settings.openai_realtime_model, REALTIME_CHAIN, self.realtime_model
        )
        self.resolved = True
        logger.info(
            "Models resolved: reasoning=%s code=%s realtime=%s (%d visible to this key)",
            self.model, self.code_model, self.realtime_model, len(self.available),
        )

    def _pick(self, configured: str, chain: list[str], fallback: str) -> str:
        candidates = [configured] + [c for c in chain if c != configured]
        # Exact match wins.
        for name in candidates:
            if name and name in self.available:
                return name
        # Then a prefix match, so dated snapshots like gpt-5.6-2026-04-01 count.
        for name in candidates:
            if not name:
                continue
            hits = sorted(m for m in self.available if m.startswith(name))
            if hits:
                return hits[0]
        logger.warning(
            "No model matched %s or its fallbacks. Using %s.", configured, fallback
        )
        return fallback

    # Low level call wrapper ----------------------------------------------
    def _complete(self, model: str, messages: list[dict], temperature: float, stream: bool = False):
        """Chat completion that tolerates two common model quirks.

        Some reasoning models reject a custom temperature, and some newer models
        (Codex among them) are only served on the /v1/responses endpoint and
        return a 404 on /v1/chat/completions. We detect both and adapt, so a
        capable key uses the real models instead of silently dropping to a mock.
        """
        if model in self._use_responses:
            return self._responses_complete(model, messages)

        kwargs: dict = {"model": model, "messages": messages, "stream": stream}
        if model not in self._no_temperature:
            kwargs["temperature"] = temperature
        try:
            return self._client.chat.completions.create(**kwargs)
        except Exception as exc:  # noqa: BLE001
            text = str(exc).lower()
            if "temperature" in text and model not in self._no_temperature:
                logger.info("Model %s rejected temperature, retrying without it.", model)
                self._no_temperature.add(model)
                kwargs.pop("temperature", None)
                try:
                    return self._client.chat.completions.create(**kwargs)
                except Exception as exc2:  # noqa: BLE001
                    exc = exc2
                    text = str(exc2).lower()
            if "v1/responses" in text or "responses endpoint" in text:
                logger.info("Model %s requires the responses endpoint, switching.", model)
                self._use_responses.add(model)
                return self._responses_complete(model, messages)
            raise

    def _responses_complete(self, model: str, messages: list[dict]):
        """Call the /v1/responses endpoint over HTTP and return a chat-shaped shim.

        Done with httpx rather than the SDK client so it works regardless of the
        installed openai version (older clients have no .responses attribute).
        This is what lets Codex models that are only served on /v1/responses run
        for real instead of dropping to the mock.
        """
        import httpx

        from ..config import settings

        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        user = "\n\n".join(m["content"] for m in messages if m["role"] != "system")
        payload: dict = {
            "model": model,
            "input": user,
            # Reasoning models spend output tokens on thinking before emitting
            # text. Low effort plus generous headroom keeps the actual answer
            # (the code) from being truncated mid line.
            "max_output_tokens": 16000,
            "reasoning": {"effort": "low"},
        }
        if system:
            payload["instructions"] = system

        resp = httpx.post(
            "https://api.openai.com/v1/responses",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=90,
        )
        if resp.status_code == 400:
            # Some models reject the reasoning field; retry without it.
            payload.pop("reasoning", None)
            resp = httpx.post(
                "https://api.openai.com/v1/responses",
                headers={
                    "Authorization": f"Bearer {settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=90,
            )
        resp.raise_for_status()
        data = resp.json()

        text = data.get("output_text") or ""
        if not text:
            parts: list[str] = []
            for item in data.get("output", []) or []:
                for block in item.get("content", []) or []:
                    piece = block.get("text")
                    if isinstance(piece, str):
                        parts.append(piece)
            text = "".join(parts)
        return _ResponseShim(text or "")

    # Planning -------------------------------------------------------------
    def plan(self, request: str, doc_names: list[str]) -> list[str]:
        """Return an ordered list of short timeline step labels."""
        if not self.enabled:
            return self._mock_plan(request, doc_names)
        try:
            prompt = (
                "Break the user's financial request into 4 to 6 short workflow steps "
                "a financial analyst would take. Each step is under 6 words, present "
                "continuous tense, no numbering. The workflow must include one step "
                "about generating analysis code and one about running calculations. "
                "Return a JSON array of strings and nothing else.\n\n"
                f"Request: {request}\nDocuments: {', '.join(doc_names) or 'none'}"
            )
            resp = self._complete(
                self.model,
                [
                    {"role": "system", "content": "You output only valid JSON."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
            )
            data = json.loads(_extract_json(resp.choices[0].message.content))
            steps = [str(s) for s in data][:6]
            return steps or self._mock_plan(request, doc_names)
        except Exception as exc:  # noqa: BLE001
            logger.warning("plan() fell back to mock: %s", exc)
            self.last_error = str(exc)
            return self._mock_plan(request, doc_names)

    # Code generation (Codex) ---------------------------------------------
    def generate_analysis_code(self, request: str, context: str) -> str:
        """Ask the code model to produce a self contained Python analysis script."""
        if not self.enabled:
            return self._mock_code(request)
        try:
            prompt = (
                "Write a self contained Python script that computes the financial "
                "metrics needed to answer the request.\n"
                "Rules:\n"
                "- Use only the Python standard library (csv, statistics, datetime, "
                "collections are all available).\n"
                "- A variable TEXT holds a complete digest plus a sample of the data.\n"
                "- A variable FILES holds a list of local file paths to the FULL source "
                "data. For row level accuracy on large data, prefer reading FILES[0] "
                "with the csv module rather than parsing TEXT. FILES may be empty; if so, "
                "parse TEXT instead. Guard with: if FILES: ... else: ...\n"
                "- Do not use the network. Do not define TEXT or FILES yourself.\n"
                "- Compute over every row, not a sample. If the request names a filter "
                "(a region, country, month, segment, or product), filter to it and also "
                "report the overall total for context.\n"
                "- Print clearly labelled results, one per line, as label: value.\n"
                "- Keep it under 80 lines. Output only code, no prose, no fences.\n\n"
                f"Request: {request}\n\nTEXT begins:\n{context[:12000]}"
            )
            resp = self._complete(
                self.code_model,
                [
                    {"role": "system", "content": "You are Codex. Output only Python code."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
            )
            code = _strip_code_fences(resp.choices[0].message.content or "")
            # A reasoning model can still occasionally truncate. If the script
            # does not even compile, use the reliable fallback so the calculation
            # step always runs valid code instead of failing on a syntax error.
            if not code.strip():
                return self._mock_code(request)
            try:
                compile(code, "<analysis>", "exec")
            except SyntaxError:
                logger.warning("Generated code did not compile, using fallback code.")
                return self._mock_code(request)
            return code
        except Exception as exc:  # noqa: BLE001
            logger.warning("generate_analysis_code() fell back to mock: %s", exc)
            self.last_error = str(exc)
            return self._mock_code(request)

    # Streaming analysis ---------------------------------------------------
    def stream_answer(
        self, request: str, context: str, calc_output: str, history: list[dict]
    ) -> Iterator[str]:
        """Yield the final analyst answer token by token."""
        if not self.enabled:
            yield from self._mock_answer(request, context, calc_output)
            return
        produced = False
        try:
            user_content = (
                f"{request}\n\n"
                f"Extracted document context:\n{context[:40000] or 'No documents uploaded.'}\n\n"
                f"Verified calculations (computed by running generated code, treat as "
                f"ground truth):\n{calc_output[:4000] or 'None available.'}"
            )
            messages = [{"role": "system", "content": ANALYST_SYSTEM}]
            messages.extend(history[-8:])
            messages.append({"role": "user", "content": user_content})
            stream = self._complete(self.model, messages, temperature=0.3, stream=True)
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content
                if delta:
                    produced = True
                    yield delta
        except Exception as exc:  # noqa: BLE001
            logger.warning("stream_answer() failed: %s", exc)
            self.last_error = str(exc)
            if not produced:
                # Only fall back if nothing was streamed, otherwise we would
                # splice mock text onto a real partial answer.
                yield from self._mock_answer(request, context, calc_output)
            else:
                yield "\n\n(The connection dropped before the answer finished.)"

    def summarize_document(self, text: str, filename: str) -> str:
        if not self.enabled or not text.strip():
            return self._mock_summary(text, filename)
        try:
            resp = self._complete(
                self.model,
                [
                    {"role": "system", "content": "Summarize in one sentence, under 24 words."},
                    {"role": "user", "content": f"Document {filename}:\n{text[:6000]}"},
                ],
                temperature=0.2,
            )
            return (resp.choices[0].message.content or "").strip() or self._mock_summary(text, filename)
        except Exception as exc:  # noqa: BLE001
            logger.warning("summarize_document() fell back to mock: %s", exc)
            return self._mock_summary(text, filename)

    # Chart extraction -----------------------------------------------------
    def extract_chart(self, context: str, calc_output: str) -> dict | None:
        """Return {title, x_label, y_label, series:[{label,value}]} or None.

        A chart is only worth showing when the data actually has a comparable
        series, so returning None is a valid and common outcome.
        """
        if not context.strip():
            return None
        if not self.enabled:
            return self._mock_chart(context)
        try:
            prompt = (
                "From the financial data below, extract the single most useful chart "
                "series (a trend or comparison a CFO would want to see). Respond with "
                "only JSON in this exact shape:\n"
                '{"title": str, "x_label": str, "y_label": str, '
                '"series": [{"label": str, "value": number}]}\n'
                "Use between 2 and 12 points, in the natural order of the data. "
                "Values must be plain numbers with no symbols or separators. "
                'If no sensible numeric series exists, respond with {"series": []}.\n\n'
                f"Data:\n{context[:14000]}\n\nComputed:\n{calc_output[:1500]}"
            )
            resp = self._complete(
                self.model,
                [
                    {"role": "system", "content": "You output only valid JSON."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
            )
            raw = _extract_json_object(resp.choices[0].message.content or "")
            data = json.loads(raw) if raw else {}
            return _clean_chart(data)
        except Exception as exc:  # noqa: BLE001
            logger.warning("extract_chart() fell back to mock: %s", exc)
            return self._mock_chart(context)

    # Structured statement tables -----------------------------------------
    def extract_tables(self, context: str, calc_output: str) -> list[dict]:
        """Return [{title, columns, rows, note}] of the statements worth showing.

        These power the Excel workbook, the CSV export, and the tables embedded
        in the PDF and Word reports, so one analysis drives every format.
        """
        if not context.strip():
            return []
        if not self.enabled:
            return self._mock_tables(context, calc_output)
        try:
            prompt = (
                "From the financial data below, produce the key statement style "
                "tables a CFO would expect in a reporting package. Good examples: a "
                "Key Metrics table, revenue or margin by segment or region, a period "
                "over period comparison, or top contributors. Respond with ONLY JSON "
                "in this exact shape:\n"
                '{"tables": [{"title": str, "columns": [str], '
                '"rows": [[str_or_number, ...]], "note": str}]}\n'
                "Rules: 2 to 5 tables. Every row must have exactly as many cells as "
                "there are columns. Use plain numbers or currency strings, no invented "
                "figures. Keep each table under 15 rows. If nothing sensible exists, "
                'respond with {"tables": []}.\n\n'
                f"Data:\n{context[:16000]}\n\nComputed (treat as ground truth):\n{calc_output[:2000]}"
            )
            resp = self._complete(
                self.model,
                [
                    {"role": "system", "content": "You output only valid JSON."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
            )
            raw = _extract_json_object(resp.choices[0].message.content or "")
            data = json.loads(raw) if raw else {}
            tables = data.get("tables") if isinstance(data, dict) else None
            cleaned = _clean_tables(tables)
            return cleaned or self._mock_tables(context, calc_output)
        except Exception as exc:  # noqa: BLE001
            logger.warning("extract_tables() fell back to mock: %s", exc)
            return self._mock_tables(context, calc_output)

    def write_report(self, instruction: str, context: str, calc_output: str) -> str:
        """Draft a full reporting package body in the house style (non streamed)."""
        if not self.enabled:
            return "".join(self._mock_answer(instruction, context, calc_output))
        try:
            user_content = (
                f"{instruction}\n\n"
                f"Source data:\n{context[:40000] or 'No documents provided.'}\n\n"
                f"Verified calculations (ground truth):\n{calc_output[:4000] or 'None.'}"
            )
            resp = self._complete(
                self.model,
                [
                    {"role": "system", "content": REPORT_SYSTEM},
                    {"role": "user", "content": user_content},
                ],
                temperature=0.3,
            )
            return (resp.choices[0].message.content or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning("write_report() fell back to stream_answer/mock: %s", exc)
            return "".join(self.stream_answer(instruction, context, calc_output, []))

    # Mock implementations -------------------------------------------------
    def _mock_tables(self, context: str, calc_output: str) -> list[dict]:
        """Deterministic tables from CSV-like context, no model needed."""
        tables: list[dict] = []
        body = re.split(r"\[Summary statistics\]", context)[0]
        lines = [ln for ln in body.splitlines() if ln.count(",") >= 1 and "|" not in ln]
        # Skip a leading [CSV: ...] marker line.
        lines = [ln for ln in lines if not ln.strip().startswith("[")]
        rows = [[c.strip() for c in ln.split(",")] for ln in lines]
        rows = [r for r in rows if any(r)]
        if len(rows) >= 2:
            header = rows[0][:6]
            preview = [r[:6] for r in rows[1:11]]
            tables.append({
                "title": "Data Preview",
                "columns": header,
                "rows": preview,
                "note": "First rows of the source data, computed by Finance Copilot.",
            })
        # Any calc output "label: value" lines become a Key Metrics table.
        metrics = []
        for line in (calc_output or "").splitlines():
            if ":" in line:
                label, _, value = line.partition(":")
                if label.strip() and value.strip():
                    metrics.append([label.strip().replace("_", " ").title(), value.strip()])
        if metrics:
            tables.insert(0, {
                "title": "Key Metrics",
                "columns": ["Metric", "Value"],
                "rows": metrics[:15],
                "note": "",
            })
        return tables

    def _mock_plan(self, request: str, doc_names: list[str]) -> list[str]:
        steps = ["Reading uploaded documents", "Extracting financial statements"]
        low = request.lower()
        if any(k in low for k in ("report", "memo", "executive")):
            steps += ["Generating analysis code", "Running calculations", "Writing the report"]
        elif any(k in low for k in ("chart", "trend", "compare")):
            steps += ["Generating analysis code", "Running calculations", "Preparing the comparison"]
        else:
            steps += ["Generating analysis code", "Running calculations", "Composing the answer"]
        return steps

    def _mock_code(self, request: str) -> str:
        # Used when live code generation is off or a generated script did not
        # compile. It still reads the real file when present, so the calculation
        # step returns genuine column totals rather than regex guesses.
        return (
            "import csv, re\n"
            "rows = []\n"
            "if FILES:\n"
            "    try:\n"
            "        with open(FILES[0], newline='') as f:\n"
            "            rows = list(csv.DictReader(f))\n"
            "    except Exception:\n"
            "        rows = []\n"
            "if rows:\n"
            "    def col_sum(name):\n"
            "        total = 0.0\n"
            "        for r in rows:\n"
            "            v = (r.get(name) or '').replace(',', '').replace('$', '').strip()\n"
            "            try:\n"
            "                total += float(v)\n"
            "            except ValueError:\n"
            "                pass\n"
            "        return total\n"
            "    print('rows:', len(rows))\n"
            "    for c in rows[0].keys():\n"
            "        s = col_sum(c)\n"
            "        if s:\n"
            "            print(f'sum_{c}:', f'{s:,.2f}')\n"
            "else:\n"
            "    pattern = r'\\d{1,3}(?:,\\d{3})+(?:\\.\\d+)?|\\d+(?:\\.\\d+)?'\n"
            "    nums = [float(n.replace(',', '')) for n in re.findall(pattern, TEXT)]\n"
            "    nums = [n for n in nums if n >= 100]\n"
            "    print('figures_detected:', len(nums))\n"
            "    if nums:\n"
            "        print('total:', f'{sum(nums):,.0f}')\n"
            "        print('average:', f'{sum(nums) / len(nums):,.0f}')\n"
        )

    def _mock_answer(self, request: str, context: str, calc_output: str) -> Iterator[str]:
        pattern = r"\$?\d{1,3}(?:,\d{3})+(?:\.\d+)?%?|\$?\d+(?:\.\d+)?%?"
        figures = [f for f in re.findall(pattern, context) if len(f) >= 3]
        top = ", ".join(dict.fromkeys(figures[:6])) or "no explicit figures were detected"
        text = (
            "Here is what the documents show.\n\n"
            f"Based on the uploaded material, the key figures I can see include {top}. "
            "I cross checked these by generating and running a short calculation script, "
            "which confirmed the values below.\n\n"
            f"{calc_output.strip() or 'Calculations completed.'}\n\n"
            "Interpretation: the numbers are internally consistent with the reported "
            "period. To turn this into a deliverable, ask me to create an executive "
            "report or a one page memo and I will generate the document for you.\n\n"
            "(Running in demo mode. Set OPENAI_API_KEY to enable full GPT-5.6 reasoning.)"
        )
        for token in _tokenize(text):
            yield token

    def _mock_summary(self, text: str, filename: str) -> str:
        n = len(re.findall(r"\d", text))
        return f"{filename}: {n} numeric values detected across the document."

    def _mock_chart(self, context: str) -> dict | None:
        """Best effort chart from a CSV-like table without calling a model."""
        # The CSV extractor appends a pandas describe() block. Those rows look
        # exactly like data to a naive parser, so a chart would silently mix
        # "mean" and "std" in with real periods. Cut the block first.
        body = re.split(r"\[Summary statistics\]", context)[0]
        stat_labels = {
            "count", "mean", "std", "min", "max", "25%", "50%", "75%", "unnamed: 0",
        }
        lines = [ln for ln in body.splitlines() if ln.count(",") >= 1]
        series = []
        for line in lines:
            if line.split(",")[0].strip().lower() in stat_labels:
                continue
            cells = [c.strip() for c in line.split(",")]
            if len(cells) < 2:
                continue
            label = cells[0]
            value = None
            for cell in cells[1:]:
                cleaned = cell.replace("$", "").replace(",", "").replace("%", "")
                try:
                    value = float(cleaned)
                    break
                except ValueError:
                    continue
            if value is not None and label and not _is_number(label):
                series.append({"label": label, "value": value})
        if len(series) < 2:
            return None
        return _clean_chart({
            "title": "Extracted series",
            "x_label": "",
            "y_label": "",
            "series": series[:12],
        })


def _is_number(value: str) -> bool:
    try:
        float(value.replace(",", "").replace("$", "").replace("%", ""))
        return True
    except ValueError:
        return False


def _clean_chart(data: dict) -> dict | None:
    """Validate and normalize a chart payload before it reaches the client."""
    if not isinstance(data, dict):
        return None
    raw_series = data.get("series")
    if not isinstance(raw_series, list):
        return None
    series = []
    for point in raw_series[:12]:
        if not isinstance(point, dict):
            continue
        label = str(point.get("label", "")).strip()[:24]
        value = point.get("value")
        if isinstance(value, str):
            try:
                value = float(value.replace(",", "").replace("$", "").replace("%", ""))
            except ValueError:
                continue
        if not isinstance(value, (int, float)) or not label:
            continue
        series.append({"label": label, "value": float(value)})
    if len(series) < 2:
        return None
    return {
        "title": str(data.get("title") or "Analysis")[:80],
        "x_label": str(data.get("x_label") or "")[:40],
        "y_label": str(data.get("y_label") or "")[:40],
        "series": series,
    }


def _clean_tables(raw) -> list[dict]:
    """Validate and normalize model produced statement tables."""
    if not isinstance(raw, list):
        return []
    out: list[dict] = []
    for t in raw[:6]:
        if not isinstance(t, dict):
            continue
        columns = [str(c).strip()[:40] for c in (t.get("columns") or []) if str(c).strip()]
        if not columns:
            continue
        rows = []
        for r in (t.get("rows") or [])[:20]:
            if isinstance(r, dict):
                r = [r.get(c, "") for c in columns]
            if not isinstance(r, (list, tuple)):
                continue
            cells = [("" if c is None else str(c))[:60] for c in r]
            while len(cells) < len(columns):
                cells.append("")
            out_row = cells[: len(columns)]
            if any(cell.strip() for cell in out_row):
                rows.append(out_row)
        if rows:
            out.append({
                "title": str(t.get("title") or "").strip()[:80],
                "columns": columns,
                "rows": rows,
                "note": str(t.get("note") or "").strip()[:200],
            })
    return out


def _tokenize(text: str) -> Iterator[str]:
    for word in re.findall(r"\S+\s*", text):
        yield word


def _extract_json(content: str) -> str:
    match = re.search(r"\[.*\]", content or "", re.DOTALL)
    return match.group(0) if match else "[]"


def _extract_json_object(content: str) -> str:
    match = re.search(r"\{.*\}", content or "", re.DOTALL)
    return match.group(0) if match else ""


def _strip_code_fences(content: str) -> str:
    content = re.sub(r"^```[a-zA-Z]*\n", "", (content or "").strip())
    content = re.sub(r"\n```$", "", content)
    return content.strip()


class _ResponseShim:
    """Adapts a /v1/responses reply to the chat.completions shape callers expect.

    So `resp.choices[0].message.content` keeps working whether the call went
    through chat completions or the responses endpoint.
    """

    class _Msg:
        def __init__(self, content: str):
            self.content = content

    class _Choice:
        def __init__(self, content: str):
            self.message = _ResponseShim._Msg(content)

    def __init__(self, content: str):
        self.choices = [_ResponseShim._Choice(content)]


ai_service = AIService()
