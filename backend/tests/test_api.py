"""End to end coverage of the flows a judge will actually exercise."""
import io
import json

CSV = (
    b"Quarter,Revenue,Net_Income\n"
    b"Q1 2024,4820000,742000\n"
    b"Q2 2024,5140000,855000\n"
    b"Q3 2024,5390000,945000\n"
    b"Q4 2024,6020000,1185000\n"
)


def _project(client, headers) -> str:
    return client.post("/projects", json={"title": "Untitled analysis"}, headers=headers).json()["id"]


def _upload(client, headers, pid, name="acme.csv", data=CSV):
    return client.post(
        f"/projects/{pid}/documents",
        files={"file": (name, io.BytesIO(data), "text/csv")},
        headers=headers,
    )


def test_health_reports_modes(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["ai_mode"] in {"live", "demo"}
    assert "reasoning" in body["models"]


def test_auth_round_trip(client, auth):
    headers = auth("judge@openai.com")
    assert client.get("/auth/me", headers=headers).json()["email"] == "judge@openai.com"


def test_protected_routes_reject_anonymous(client):
    assert client.get("/projects").status_code == 401
    assert client.get("/auth/me").status_code == 401


def test_wrong_code_is_rejected(client):
    client.post("/auth/request-code", json={"email": "nope@example.com"})
    r = client.post("/auth/verify", json={"email": "nope@example.com", "code": "000000"})
    assert r.status_code == 400


def test_upload_extracts_and_summarizes(client, auth):
    headers = auth()
    pid = _project(client, headers)
    body = _upload(client, headers, pid).json()
    assert body["status"] == "ready"
    assert body["summary"]


def test_upload_rejects_unsupported_type(client, auth):
    headers = auth()
    pid = _project(client, headers)
    r = _upload(client, headers, pid, name="x.exe", data=b"MZ")
    assert r.status_code == 415


def test_upload_neutralizes_path_traversal(client, auth):
    """A crafted filename must never escape the upload directory."""
    import os
    from app.config import settings

    headers = auth()
    pid = _project(client, headers)
    r = _upload(client, headers, pid, name="../../../../tmp/pwned.csv")
    assert r.status_code == 200
    assert not os.path.exists("/tmp/pwned.csv")
    stored = os.listdir(settings.upload_dir)
    assert all(".." not in name for name in stored)


def test_document_request_in_chat_skips_chart(client, auth):
    """Asking for a report in chat must deliver a file and not render a graph."""
    headers = auth()
    pid = _project(client, headers)
    _upload(client, headers, pid)

    events = []
    with client.stream(
        "POST", f"/projects/{pid}/chat",
        json={"message": "Create a report for this company"}, headers=headers,
    ) as stream:
        assert stream.status_code == 200
        for line in stream.iter_lines():
            if line.startswith("event:"):
                events.append(line.split(": ", 1)[1])

    assert "answer_done" in events
    # A document request must not push a chart into the conversation.
    assert "chart" not in events
    assert "artifact" in events

    bundle = client.get(f"/projects/{pid}", headers=headers).json()
    assert bundle["messages"][-1]["chart"] is None
    assert any(a["kind"] == "report_pdf" for a in bundle["artifacts"])


def test_agent_streams_workflow_and_persists(client, auth):
    headers = auth()
    pid = _project(client, headers)
    _upload(client, headers, pid)

    events, answer, chart = [], "", None
    with client.stream(
        "POST", f"/projects/{pid}/chat",
        json={"message": "Analyze the revenue trend"}, headers=headers,
    ) as stream:
        assert stream.status_code == 200
        for line in stream.iter_lines():
            if line.startswith("event:"):
                events.append(line.split(": ", 1)[1])
            elif line.startswith("data:"):
                payload = json.loads(line[5:].strip())
                answer += payload.get("text", "")
                chart = payload.get("chart") or chart

    # The visible workflow is the product's trust surface: these must all appear.
    for required in ("run_started", "plan", "code", "calc", "answer_start", "answer_done"):
        assert required in events, f"missing {required} event"
    assert "error" not in events
    assert answer.strip()

    bundle = client.get(f"/projects/{pid}", headers=headers).json()
    assert bundle["messages"][-1]["role"] == "assistant"
    assert bundle["project"]["title"] != "Untitled analysis"
    # The Python that produced the answer is kept with the message so it stays
    # visible in the chat history, not only the live timeline.
    assert bundle["messages"][-1]["analysis_code"]


def test_chart_series_is_clean(client, auth):
    """A chart must carry real periods, never pandas describe() rows."""
    headers = auth()
    pid = _project(client, headers)
    _upload(client, headers, pid)
    with client.stream(
        "POST", f"/projects/{pid}/chat",
        json={"message": "Chart the revenue trend"}, headers=headers,
    ) as stream:
        chart = None
        for line in stream.iter_lines():
            if line.startswith("data:"):
                payload = json.loads(line[5:].strip())
                chart = payload.get("chart") or chart
    if chart:  # a chart is optional, but if present it must be sane
        labels = {p["label"].lower() for p in chart["series"]}
        assert not labels & {"count", "mean", "std", "min", "max", "25%", "50%", "75%"}
        assert all(isinstance(p["value"], (int, float)) for p in chart["series"])


def test_artifacts_generate_download_and_stay_unique(client, auth):
    headers = auth()
    pid = _project(client, headers)
    _upload(client, headers, pid)

    for kind, magic in (("report_pdf", b"%PDF"), ("memo_docx", b"PK")):
        created = client.post(f"/projects/{pid}/artifacts", json={"kind": kind}, headers=headers)
        assert created.status_code == 200, created.text
        aid = created.json()["id"]

        got = client.get(f"/projects/{pid}/artifacts/{aid}/download", headers=headers)
        assert got.status_code == 200
        assert got.content.startswith(magic)

        # Regression: a plain link with no header used to 401 in the browser.
        assert client.get(f"/projects/{pid}/artifacts/{aid}/download").status_code == 401

        token = client.get(f"/projects/{pid}/artifacts/{aid}/token", headers=headers).json()["token"]
        assert client.get(
            f"/projects/{pid}/artifacts/{aid}/download?token={token}"
        ).status_code == 200

    # Regression: two reports with the same title must not overwrite each other.
    from app.database import SessionLocal
    from app import models

    a = client.post(f"/projects/{pid}/artifacts", json={"kind": "report_pdf"}, headers=headers).json()
    b = client.post(f"/projects/{pid}/artifacts", json={"kind": "report_pdf"}, headers=headers).json()
    db = SessionLocal()
    paths = {db.get(models.Artifact, a["id"]).path, db.get(models.Artifact, b["id"]).path}
    db.close()
    assert len(paths) == 2


def test_projects_are_isolated_between_accounts(client, auth):
    owner = auth("owner@example.com")
    attacker = auth("attacker@evil.com")
    pid = _project(client, owner)

    assert client.get(f"/projects/{pid}", headers=attacker).status_code == 404
    assert client.delete(f"/projects/{pid}", headers=attacker).status_code == 404
    assert client.post(
        f"/projects/{pid}/artifacts", json={"kind": "report_pdf"}, headers=attacker
    ).status_code == 404


def test_download_token_cannot_be_used_as_a_session():
    from app.security import create_download_token, decode_session_token

    token = create_download_token("user-1", "artifact-1")
    assert decode_session_token(token) is None


def test_voice_requires_a_key(client, auth):
    """Without a key the endpoint must explain itself rather than 500."""
    from app.config import settings

    if settings.openai_api_key:
        return
    r = client.post("/voice/session", headers=auth())
    assert r.status_code == 503
    assert "OPENAI_API_KEY" in r.json()["detail"]


def test_voice_accepts_project_id_body(client, auth):
    """The voice session must accept a project id so it can ground on documents."""
    from app.config import settings

    if settings.openai_api_key:
        return
    headers = auth()
    pid = _project(client, headers)
    # A body with a project id must still be handled cleanly (503 without a key).
    r = client.post("/voice/session", json={"project_id": pid}, headers=headers)
    assert r.status_code == 503


def test_voice_instructions_are_grounded_in_documents(client, auth):
    """The spoken analyst prompt must embed the uploaded document, not a stub."""
    from app.database import SessionLocal
    from app.models import User
    from app.routers.voice import _build_instructions, BASE_INSTRUCTIONS

    headers = auth("grounded@example.com")
    pid = _project(client, headers)
    _upload(client, headers, pid)

    db = SessionLocal()
    user = db.query(User).filter(User.email == "grounded@example.com").first()
    instructions, doc_names = _build_instructions(db, user, pid)
    db.close()

    # The extracted numbers and the file name must be present in the prompt, and
    # the analyst must be told not to ask for the file again.
    assert "acme.csv" in doc_names
    assert "5140000" in instructions or "Revenue" in instructions
    assert "never ask" in instructions.lower()
    assert instructions != BASE_INSTRUCTIONS


def test_all_four_export_formats_generate_and_download(client, auth):
    """PDF, DOCX, XLSX, and CSV must all generate and download intact."""
    headers = auth()
    pid = _project(client, headers)
    _upload(client, headers, pid)

    checks = {
        "report_pdf": b"%PDF",
        "memo_docx": b"PK",
        "model_xlsx": b"PK",  # xlsx is a zip container
        "data_csv": b"Finance Copilot",
    }
    for kind, magic in checks.items():
        created = client.post(f"/projects/{pid}/artifacts", json={"kind": kind}, headers=headers)
        assert created.status_code == 200, created.text
        aid = created.json()["id"]
        got = client.get(f"/projects/{pid}/artifacts/{aid}/download", headers=headers)
        assert got.status_code == 200
        assert got.content.startswith(magic), kind


def test_pack_generates_all_formats_without_chat_spam(client, auth):
    """A pack from the buttons returns all formats and posts no chat message."""
    headers = auth()
    pid = _project(client, headers)
    _upload(client, headers, pid)

    before = len(client.get(f"/projects/{pid}", headers=headers).json()["messages"])
    r = client.post(f"/projects/{pid}/artifacts/pack", json={}, headers=headers)
    assert r.status_code == 200, r.text
    kinds = {a["kind"] for a in r.json()}
    assert kinds == {"report_pdf", "memo_docx", "model_xlsx", "data_csv"}

    messages = client.get(f"/projects/{pid}", headers=headers).json()["messages"]
    # Button driven generation must not spam the conversation.
    assert len(messages) == before


def test_scoped_pack_filters_and_labels(client, auth):
    """A scoped request must label the artifact with the scope and a content name."""
    headers = auth()
    pid = _project(client, headers)
    _upload(client, headers, pid)
    r = client.post(
        f"/projects/{pid}/artifacts/pack",
        json={"kinds": ["data_csv"], "scope": "Germany", "subject": "sales report for Germany"},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    title = r.json()[0]["title"]
    assert "Germany" in title
    assert "Sales" in title  # the subject qualifier is reflected in the name


def test_upload_names_the_conversation(client, auth):
    """After an upload the project should not stay 'Untitled analysis'."""
    headers = auth()
    pid = _project(client, headers)
    _upload(client, headers, pid, name="Nexova_Q3_2025.csv")
    title = client.get(f"/projects/{pid}", headers=headers).json()["project"]["title"]
    assert title != "Untitled analysis"
    assert "Nexova" in title


def test_voice_transcript_round_trips(client, auth):
    """The voice transcript must persist and come back on the project bundle."""
    headers = auth()
    pid = _project(client, headers)
    turns = [{"role": "user", "text": "Which region led?"}, {"role": "assistant", "text": "North America."}]
    r = client.put(f"/projects/{pid}/voice-transcript", json={"turns": turns}, headers=headers)
    assert r.status_code == 200 and r.json()["turns"] == 2
    bundle = client.get(f"/projects/{pid}", headers=headers).json()
    assert bundle["voice_transcript"][1]["text"] == "North America."


def test_project_rename(client, auth):
    headers = auth()
    pid = _project(client, headers)
    r = client.patch(f"/projects/{pid}", json={"title": "Nexova Q3 Review"}, headers=headers)
    assert r.status_code == 200
    assert client.get(f"/projects/{pid}", headers=headers).json()["project"]["title"] == "Nexova Q3 Review"


def test_document_insights_endpoint(client, auth):
    """A tabular upload must expose a dashboard feed with dimensions and KPIs."""
    headers = auth()
    pid = _project(client, headers)
    up = _upload(client, headers, pid)
    doc_id = up.json()["id"]
    r = client.get(f"/projects/{pid}/documents/{doc_id}/insights", headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["available"] is True
    ins = body["insights"]
    assert ins["row_count"] >= 1
    assert isinstance(ins["dimensions"], dict)
    assert isinstance(ins["kpis"], list)


def test_generation_intent_detection():
    """The chat and voice path must recognize document requests and scopes."""
    from app.services.generation import detect_generation_request

    got = detect_generation_request("generate a sales report just for Germany")
    assert got and got["kinds"] == ["report_pdf"] and got["scope"] == "Germany"
    assert detect_generation_request("make the full pack")["kinds"] == [
        "report_pdf", "memo_docx", "model_xlsx", "data_csv"
    ]
    assert detect_generation_request("what is the gross margin?") is None


def test_request_code_is_rate_limited(client):
    """Repeated requests for one address must be throttled, not unlimited."""
    email = "flood@example.com"
    statuses = [
        client.post("/auth/request-code", json={"email": email}).status_code
        for _ in range(7)
    ]
    assert 429 in statuses, statuses
    assert statuses[0] == 200
