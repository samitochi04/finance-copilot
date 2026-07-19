// Lightweight API client. Talks to the FastAPI backend through the Vite proxy
// at /api. The session token is stored in localStorage and persists for the
// 30 day lifetime of the JWT.

const BASE = "/api";
const TOKEN_KEY = "fc_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(t) {
  if (t) localStorage.setItem(TOKEN_KEY, t);
  else localStorage.removeItem(TOKEN_KEY);
}

function authHeaders(extra = {}) {
  const token = getToken();
  return token ? { ...extra, Authorization: `Bearer ${token}` } : extra;
}

async function handle(res) {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch (e) {
      // non JSON error body
    }
    if (res.status === 401) setToken(null);
    throw new Error(detail);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? res.json() : res;
}

export const api = {
  async requestCode(email) {
    return handle(
      await fetch(`${BASE}/auth/request-code`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      })
    );
  },
  async verify(email, code) {
    return handle(
      await fetch(`${BASE}/auth/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, code }),
      })
    );
  },
  async me() {
    return handle(await fetch(`${BASE}/auth/me`, { headers: authHeaders() }));
  },
  async listProjects() {
    return handle(await fetch(`${BASE}/projects`, { headers: authHeaders() }));
  },
  async createProject(title) {
    return handle(
      await fetch(`${BASE}/projects`, {
        method: "POST",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ title }),
      })
    );
  },
  async getProject(id) {
    return handle(await fetch(`${BASE}/projects/${id}`, { headers: authHeaders() }));
  },
  async deleteProject(id) {
    return handle(
      await fetch(`${BASE}/projects/${id}`, { method: "DELETE", headers: authHeaders() })
    );
  },
  async uploadDocument(projectId, file) {
    const form = new FormData();
    form.append("file", file);
    return handle(
      await fetch(`${BASE}/projects/${projectId}/documents`, {
        method: "POST",
        headers: authHeaders(),
        body: form,
      })
    );
  },
  async deleteDocument(projectId, docId) {
    return handle(
      await fetch(`${BASE}/projects/${projectId}/documents/${docId}`, {
        method: "DELETE",
        headers: authHeaders(),
      })
    );
  },
  async generateArtifact(projectId, payload) {
    return handle(
      await fetch(`${BASE}/projects/${projectId}/artifacts`, {
        method: "POST",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(payload),
      })
    );
  },
  async generatePack(projectId, payload = {}) {
    return handle(
      await fetch(`${BASE}/projects/${projectId}/artifacts/pack`, {
        method: "POST",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(payload),
      })
    );
  },
  async saveVoiceTranscript(projectId, turns) {
    return handle(
      await fetch(`${BASE}/projects/${projectId}/voice-transcript`, {
        method: "PUT",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ turns }),
      })
    );
  },
  async renameProject(projectId, title) {
    return handle(
      await fetch(`${BASE}/projects/${projectId}`, {
        method: "PATCH",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ title }),
      })
    );
  },
  async documentInsights(projectId, docId) {
    return handle(
      await fetch(`${BASE}/projects/${projectId}/documents/${docId}/insights`, {
        headers: authHeaders(),
      })
    );
  },
  // A plain <a href> cannot send an Authorization header, which is why a
  // direct link returned 401. Fetch the file with credentials, then hand the
  // browser a blob to save. Keeps the endpoint authenticated with no token in
  // the URL and no public file paths.
  async downloadArtifact(projectId, artifactId, suggestedName) {
    const res = await fetch(
      `${BASE}/projects/${projectId}/artifacts/${artifactId}/download`,
      { headers: authHeaders() }
    );
    if (!res.ok) {
      let detail = "Download failed";
      try {
        const body = await res.json();
        detail = body.detail || detail;
      } catch (e) {
        // response was not JSON
      }
      if (res.status === 401) setToken(null);
      throw new Error(detail);
    }
    const blob = await res.blob();
    const disposition = res.headers.get("content-disposition") || "";
    const match = disposition.match(/filename\*?=(?:UTF-8'')?"?([^\";]+)"?/i);
    const filename = decodeURIComponent(match?.[1] || suggestedName || "finance-copilot-document");

    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    // Revoke on the next tick so Safari has time to start the download.
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    return filename;
  },
  async voiceSession(projectId) {
    return handle(
      await fetch(`${BASE}/voice/session`, {
        method: "POST",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ project_id: projectId || null }),
      })
    );
  },
};

// Stream the agent workflow. onEvent receives {event, data} objects parsed from
// the SSE stream. EventSource only supports GET, so we parse SSE manually from a
// POST fetch body.
export async function streamChat(projectId, message, onEvent) {
  // Guard against a stalled stream leaving the UI stuck: if no data arrives for
  // a while, abort so the caller can recover and re-enable the composer.
  const controller = new AbortController();
  let idle;
  const resetIdle = () => {
    clearTimeout(idle);
    // Reasoning models can think for a while before emitting, and document
    // generation blocks briefly. Only abort after a long genuine silence.
    idle = setTimeout(() => controller.abort(), 180000);
  };
  resetIdle();

  let res;
  try {
    res = await fetch(`${BASE}/projects/${projectId}/chat`, {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ message }),
      signal: controller.signal,
    });
  } catch (e) {
    clearTimeout(idle);
    throw new Error("The analysis stalled. Please try again.");
  }
  if (!res.ok || !res.body) {
    clearTimeout(idle);
    throw new Error("Failed to start analysis");
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      resetIdle();
      buffer += decoder.decode(value, { stream: true });
      const chunks = buffer.split("\n\n");
      buffer = chunks.pop() || "";
      for (const chunk of chunks) {
        const evt = parseSse(chunk);
        if (evt) onEvent(evt);
      }
    }
  } finally {
    clearTimeout(idle);
  }
}

function parseSse(chunk) {
  let event = "message";
  let data = "";
  for (const line of chunk.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data += line.slice(5).trim();
  }
  if (!data) return null;
  try {
    return { event, data: JSON.parse(data) };
  } catch (e) {
    return { event, data: {} };
  }
}
