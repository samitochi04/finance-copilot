"""Agent workflow: plan, generate code, run calculations, chart, stream answer.

The agent turns one user request into a visible timeline of steps and a final
streamed answer. Every phase is emitted as a server sent event so the frontend
can render the live agent timeline and the token by token response.

Two things are deliberate here. First, the plan comes from the model but the
structure does not depend on the model's wording: we classify the returned
labels and inject a code step and a calculation step if the model omitted them,
so the core loop always runs. Second, every phase is guarded, and failures are
emitted as an error event and recorded on the run rather than silently
truncating the stream.
"""
import json
import logging
from collections.abc import Iterator

from sqlalchemy.orm import Session

from ..models import AgentStep, AnalysisRun, Document, Message, Project
from .ai import ai_service
from .extraction import detect_kind
from . import generation
from .generation import detect_inline_report_request
from .sandbox import run_analysis

logger = logging.getLogger("finance_copilot.agent")


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _classify(label: str) -> str:
    low = label.lower()
    if any(k in low for k in ("code", "script", "python", "formula")):
        return "code"
    if any(k in low for k in ("calc", "comput", "run", "execut", "verif")):
        return "calc"
    if any(k in low for k in ("chart", "visual", "plot", "graph")):
        return "chart"
    return "generic"


def _build_plan(request: str, doc_names: list[str], has_docs: bool) -> list[tuple[str, str]]:
    """Return [(label, kind)] with the code and calculation steps guaranteed."""
    labels = ai_service.plan(request, doc_names)
    plan = [(label, _classify(label)) for label in labels]
    kinds = {kind for _, kind in plan}

    # The visible timeline is the product's trust surface, so the code and
    # calculation phases must always be present even if the planner rephrased
    # them into something we did not recognize.
    insert_at = max(len(plan) - 1, 1)
    if "calc" not in kinds:
        plan.insert(insert_at, ("Running calculations", "calc"))
        insert_at = max(len(plan) - 1, 1)
    if "code" not in kinds:
        idx = next((i for i, (_, k) in enumerate(plan) if k == "calc"), insert_at)
        plan.insert(idx, ("Generating analysis code", "code"))
    if has_docs and "chart" not in kinds:
        idx = next((i for i, (_, k) in enumerate(plan) if k == "calc"), len(plan) - 1)
        plan.insert(idx + 1, ("Preparing the chart", "chart"))
    return plan[:8]


def run_agent(db: Session, project_id: str, request: str) -> Iterator[str]:
    """Generator yielding SSE strings for one analysis run."""
    run = AnalysisRun(project_id=project_id, request=request, status="running")
    db.add(run)
    db.commit()
    db.refresh(run)
    yield sse("run_started", {"run_id": run.id})

    try:
        docs = db.query(Document).filter(Document.project_id == project_id).all()
        context = "\n\n".join(
            f"### {d.filename}\n{d.extracted_text}" for d in docs if d.extracted_text
        )
        doc_names = [d.filename for d in docs]
        # The real source files, so generated code can read every row for exact
        # figures rather than being limited to the text budget.
        import os as _os

        data_files = [
            d.path for d in docs
            if detect_kind(d.filename or "") in ("csv", "xlsx")
            and d.path and _os.path.exists(d.path)
        ]

        # Detect a document request up front. When the user asks for a report,
        # the deliverable is the output, not a chart, so we skip the chart step
        # and never attach a graph to the reply. This fixes reports that used to
        # come back as a graph in the chat.
        gen = generation.detect_generation_request(request)
        is_generation = bool(gen and context.strip())
        # Inline report: user wants a full written report in the chat reply, not
        # a file. The answer prompt is switched to report mode for this.
        is_inline_report = (not is_generation) and detect_inline_report_request(request)

        plan = _build_plan(request, doc_names, bool(context.strip()))
        if is_generation:
            plan = [(label, kind) for (label, kind) in plan if kind != "chart"]
        steps: list[AgentStep] = []
        for i, (label, kind) in enumerate(plan):
            step = AgentStep(run_id=run.id, order_index=i, label=label, status="pending")
            db.add(step)
            steps.append(step)
        db.commit()
        yield sse("plan", {
            "steps": [
                {"id": s.id, "label": s.label, "kind": k}
                for s, (_, k) in zip(steps, plan)
            ]
        })

        calc_output = ""
        code = ""
        chart: dict | None = None

        for step, (_, kind) in zip(steps, plan):
            step.status = "running"
            db.commit()
            yield sse("step_update", {"id": step.id, "status": "running"})

            try:
                if kind == "code":
                    code = ai_service.generate_analysis_code(request, context)
                    step.detail = code
                    yield sse("code", {"id": step.id, "code": code})
                elif kind == "calc":
                    calc_output = (
                        run_analysis(code, context, data_files) if code else "No code to run."
                    )
                    step.detail = calc_output
                    yield sse("calc", {"id": step.id, "output": calc_output})
                elif kind == "chart":
                    chart = ai_service.extract_chart(context, calc_output)
                    if chart:
                        step.detail = json.dumps(chart)
                        run.chart = step.detail
                        yield sse("chart", {"id": step.id, "chart": chart})
                    else:
                        step.label = "No chart for this data"
                step.status = "done"
            except Exception as exc:  # noqa: BLE001
                # One bad step should degrade the run, not kill it.
                logger.exception("Step '%s' failed", step.label)
                step.status = "failed"
                step.detail = str(exc)[:500]
            db.commit()
            yield sse("step_update", {
                "id": step.id, "status": step.status, "label": step.label
            })

        # If the user asked for a document, produce it now and stream a short
        # confirmation instead of a generic answer. This is what makes "generate
        # a sales report for Germany" actually deliver a file, in chat or by voice.
        if is_generation:
            yield sse("answer_start", {"run_id": run.id})
            # Generation blocks for a few seconds (a couple of model calls plus
            # rendering the files). Emit a progress line first so the stream stays
            # active and the client's idle timeout cannot fire and drop the run.
            yield sse("answer_delta", {"text": "Preparing your document. One moment...\n\n"})
            try:
                project = db.get(Project, project_id)
                artifacts, summary = generation.generate(
                    db, project, gen["kinds"], scope=gen.get("scope"),
                    subject=request, post_message=False,
                )
                for a in artifacts:
                    yield sse("artifact", {
                        "id": a.id, "title": a.title, "kind": a.kind,
                    })
                answer = summary
            except Exception as exc:  # noqa: BLE001
                logger.exception("In chat generation failed")
                answer = (
                    "I ran the analysis but could not build the document. "
                    "You can try the Deliverables buttons, or ask again."
                )
            # Stream the real confirmation; the persisted content is just the
            # summary, so a page refresh shows a clean message.
            yield sse("answer_delta", {"text": answer})
            db.add(Message(
                project_id=project_id, role="assistant", content=answer, run_id=run.id,
                analysis_code=code or None, analysis_output=calc_output or None,
                chart=None,  # a document reply should not render a graph in chat
            ))
            run.status = "done"
            db.commit()
            yield sse("answer_done", {"run_id": run.id, "content": answer, "chart": None})
            return

        history = _history(db, project_id)
        yield sse("answer_start", {"run_id": run.id})
        full: list[str] = []
        try:
            if is_inline_report:
                # Write the full report as the answer, not a file. Use the same
                # structured prompt as the document generator but stream it so the
                # user sees the text appear word by word in the conversation.
                report_text = ai_service.write_report(
                    generation.DEFAULT_INSTRUCTION, context, calc_output or ""
                ).strip()
                report_text = report_text or "No report could be produced from the available data."
                for token in _tokenize(report_text):
                    full.append(token)
                    yield sse("answer_delta", {"text": token})
            else:
                for token in ai_service.stream_answer(request, context, calc_output, history):
                    full.append(token)
                    yield sse("answer_delta", {"text": token})
        except Exception:  # noqa: BLE001
            logger.exception("Streaming answer failed, falling back to a single write")

        answer = "".join(full).strip()
        if not answer:
            # The stream errored or returned nothing. Produce a non streaming
            # answer so the user still gets a reply and it is persisted, rather
            # than a hung stream and a lost message.
            try:
                answer = ai_service.write_report(
                    "Answer the user's question concisely and directly from the data.",
                    context, calc_output,
                ).strip()
            except Exception:  # noqa: BLE001
                answer = ""
            answer = answer or "I could not produce an answer for that request."
            for word in answer.split(" "):
                yield sse("answer_delta", {"text": word + " "})

        db.add(Message(
            project_id=project_id,
            role="assistant",
            content=answer,
            run_id=run.id,
            analysis_code=code or None,
            analysis_output=calc_output or None,
            chart=json.dumps(chart) if chart else None,
        ))
        run.status = "done"
        db.commit()
        yield sse("answer_done", {"run_id": run.id, "content": answer, "chart": chart})

    except Exception as exc:  # noqa: BLE001
        logger.exception("Agent run failed")
        message = "The analysis could not be completed. Please try again."
        # A mid transaction failure leaves the session unusable, so roll back
        # first, then persist the error on a clean session. Without this the
        # error message itself fails to save and the reply seems to vanish.
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
        try:
            fresh_run = db.get(AnalysisRun, run.id)
            if fresh_run:
                fresh_run.status = "failed"
                fresh_run.error = str(exc)[:500]
            db.add(Message(
                project_id=project_id, role="assistant", content=message, run_id=None
            ))
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
        yield sse("error", {"message": message, "detail": str(exc)[:200]})


def _history(db: Session, project_id: str) -> list[dict]:
    rows = (
        db.query(Message)
        .filter(Message.project_id == project_id)
        .order_by(Message.created_at.asc())
        .all()
    )
    return [{"role": m.role, "content": m.content} for m in rows]
