import { useCallback, useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { AlertCircle, ArrowUp, AudioLines, BarChart3, PanelLeftOpen, Sparkles, X } from "lucide-react";
import { api, streamChat } from "../lib/api.js";
import Sidebar from "../components/Sidebar.jsx";
import UploadZone from "../components/UploadZone.jsx";
import Conversation from "../components/Conversation.jsx";
import ArtifactBar from "../components/ArtifactBar.jsx";
import VoicePanel from "../components/VoicePanel.jsx";
import InsightsDashboard from "../components/InsightsDashboard.jsx";
import TranscriptDrawer from "../components/TranscriptDrawer.jsx";
import Toaster from "../components/Toaster.jsx";
import Logo from "../components/Logo.jsx";

const SUGGESTIONS = [
  "Analyze this company like a financial analyst",
  "What was the quarterly profit and why did margins move?",
  "Summarize the key financial risks",
  "Create an executive report",
];

export default function Workspace() {
  const [projects, setProjects] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [bundle, setBundle] = useState(null); // {project, documents, messages, artifacts}
  const [input, setInput] = useState("");
  const [live, setLive] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [notice, setNotice] = useState("");
  const [dashboardOpen, setDashboardOpen] = useState(false);
  const [transcriptOpen, setTranscriptOpen] = useState(false);
  const [voiceTurns, setVoiceTurns] = useState([]);
  const [toasts, setToasts] = useState([]);
  const inputRef = useRef(null);
  const voiceRef = useRef(null);
  const prevPidRef = useRef(null);
  const saveTimer = useRef(null);

  // Load the persisted transcript when the project changes (not on every bundle
  // reload, so live turns are not wiped when the conversation refreshes).
  useEffect(() => {
    const pid = bundle?.project?.id;
    if (pid && pid !== prevPidRef.current) {
      prevPidRef.current = pid;
      setVoiceTurns(bundle.voice_transcript || []);
    }
  }, [bundle]);

  // Append a voice turn and persist the whole transcript, debounced.
  const addVoiceTurn = useCallback(
    (turn) => {
      setVoiceTurns((prev) => {
        const next = [...prev, turn];
        clearTimeout(saveTimer.current);
        const pid = activeId;
        saveTimer.current = setTimeout(() => {
          api.saveVoiceTranscript(pid, next).catch(() => {});
        }, 1000);
        return next;
      });
    },
    [activeId]
  );

  const pushToast = useCallback((toast) => {
    const id = `t-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev, { id, ...toast }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, toast.duration || 6000);
  }, []);
  const dismissToast = useCallback(
    (id) => setToasts((prev) => prev.filter((t) => t.id !== id)),
    []
  );

  // Quote a figure from the Insights dashboard into the composer, then focus it
  // so the user can add a question before sending. The dashboard belongs to this
  // project, so the quote lands in this conversation.
  const quoteToChat = useCallback((text) => {
    setDashboardOpen(false);
    setInput((cur) => (cur ? `${cur}\n${text}` : `${text}\n`));
    pushToast({ kind: "info", message: "Added to your message. Ask the analyst about it." });
    setTimeout(() => inputRef.current?.focus(), 150);
  }, [pushToast]);

  const loadProjects = useCallback(async () => {
    const list = await api.listProjects();
    setProjects(list);
    return list;
  }, []);

  const loadBundle = useCallback(async (id) => {
    const data = await api.getProject(id);
    setBundle(data);
  }, []);

  useEffect(() => {
    (async () => {
      const list = await loadProjects();
      if (list.length) {
        setActiveId(list[0].id);
      } else {
        const p = await api.createProject("Untitled analysis");
        setProjects([p]);
        setActiveId(p.id);
      }
    })();
  }, [loadProjects]);

  useEffect(() => {
    if (activeId) loadBundle(activeId);
    setLive(null);
  }, [activeId, loadBundle]);

  useEffect(() => {
    if (!notice) return undefined;
    const t = setTimeout(() => setNotice(""), 6000);
    return () => clearTimeout(t);
  }, [notice]);

  async function newProject() {
    const p = await api.createProject("Untitled analysis");
    setProjects((prev) => [p, ...prev]);
    setActiveId(p.id);
  }

  async function handleUpload(file) {
    setUploading(true);
    try {
      const doc = await api.uploadDocument(activeId, file);
      setBundle((b) => ({ ...b, documents: [...b.documents, doc] }));
      if (doc.status === "ready") {
        pushToast({
          kind: "success",
          title: "File analyzed",
          message: `${doc.filename} is ready. Insights dashboard populated.`,
          action: { label: "Open dashboard" },
          onAction: () => setDashboardOpen(true),
        });
      }
    } catch (e) {
      setNotice(e.message);
    } finally {
      setUploading(false);
    }
  }

  async function removeDoc(docId) {
    await api.deleteDocument(activeId, docId);
    setBundle((b) => ({ ...b, documents: b.documents.filter((d) => d.id !== docId) }));
  }

  async function send(text) {
    const message = (text ?? input).trim();
    if (!message || live) return;
    setInput("");
    setBundle((b) => ({
      ...b,
      messages: [...b.messages, { id: `tmp-${Date.now()}`, role: "user", content: message }],
    }));
    setLive({ steps: [], code: "", calc: "", answering: false, answer: "", chart: null, error: "", status: "Starting analysis..." });

    try {
      await streamChat(activeId, message, (evt) => {
        setLive((cur) => {
          if (!cur) return cur;
          const next = { ...cur };
          switch (evt.event) {
            case "plan":
              next.steps = evt.data.steps.map((s) => ({ ...s, status: "pending" }));
              next.status = "Planning the workflow...";
              break;
            case "step_update": {
              next.steps = next.steps.map((s) =>
                s.id === evt.data.id
                  ? { ...s, status: evt.data.status, label: evt.data.label || s.label }
                  : s
              );
              // Find the currently running step and surface its label.
              const running = next.steps.find((s) => s.status === "running");
              if (running) next.status = running.label + "...";
              break;
            }
            case "code":
              next.code = evt.data.code;
              next.status = "Codex wrote the analysis script. Running it...";
              break;
            case "calc":
              next.calc = evt.data.output;
              next.status = "Calculations verified. Drafting the answer...";
              break;
            case "chart":
              next.chart = evt.data.chart;
              break;
            case "error":
              next.error = evt.data.message;
              next.answering = false;
              next.status = "";
              break;
            case "answer_start":
              next.answering = true;
              next.answer = "";
              next.status = "";
              break;
            case "answer_delta":
              next.answer = cur.answer + evt.data.text;
              next.status = "";
              break;
            case "artifact":
              pushToast({
                kind: "file",
                title: "Document ready",
                message: `${evt.data.title} was added to Deliverables.`,
              });
              break;
            default:
              break;
          }
          return next;
        });
      });
    } catch (e) {
      setLive((cur) => (cur ? { ...cur, error: e.message, answering: false } : cur));
      // Give the message a beat on screen before the refresh clears it.
      await new Promise((r) => setTimeout(r, 2500));
    }

    // Refresh persisted state (assistant message, title, chart) and clear live.
    // Wrapped so a failed refresh can never leave the composer disabled.
    try {
      await Promise.all([loadBundle(activeId), loadProjects()]);
    } catch (e) {
      /* ignore refresh errors; clearing live below is what matters */
    } finally {
      setLive(null);
    }
  }

  async function generate(kind) {
    setGenerating(true);
    setNotice("");
    try {
      const a = await api.generateArtifact(activeId, { kind });
      await loadBundle(activeId);
      pushToast({
        kind: "file",
        title: "Document ready",
        message: `${a.title} is ready to download.`,
      });
    } catch (e) {
      setNotice(e.message);
    } finally {
      setGenerating(false);
    }
  }

  // A real analyst hands you the whole package. One request, one analysis, four
  // formats, one summary message, then refresh.
  async function generatePack() {
    setGenerating(true);
    setNotice("");
    try {
      const made = await api.generatePack(activeId, {});
      await loadBundle(activeId);
      pushToast({
        kind: "success",
        title: "Full package ready",
        message: `${made.length} deliverables generated from one analysis.`,
      });
    } catch (e) {
      setNotice(e.message);
      await loadBundle(activeId);
    } finally {
      setGenerating(false);
    }
  }

  async function download(artifact) {
    setNotice("");
    try {
      await api.downloadArtifact(activeId, artifact.id, artifact.title);
    } catch (e) {
      setNotice(e.message);
    }
  }

  const messages = bundle?.messages || [];
  const empty = messages.length === 0 && !live;

  return (
    <div className="flex h-screen overflow-hidden bg-canvas">
      {!collapsed && (
        <Sidebar
          projects={projects}
          activeId={activeId}
          onSelect={setActiveId}
          onNew={newProject}
          onCollapse={() => setCollapsed(true)}
        />
      )}

      <main className="relative flex flex-1 flex-col overflow-hidden">
        <header className="flex h-14 items-center justify-between border-b border-line px-6">
          <div className="flex items-center gap-3">
            {collapsed && (
              <button
                onClick={() => setCollapsed(false)}
                className="rounded-[6px] p-1.5 text-muted hover:bg-soft hover:text-ink"
              >
                <PanelLeftOpen className="h-4 w-4" />
              </button>
            )}
            <span className="text-[15px] font-500 text-ink" style={{ fontWeight: 500 }}>
              {bundle?.project?.title || "New analysis"}
            </span>
          </div>
          <div className="flex items-center gap-2">
            {(bundle?.documents || []).some(
              (d) => d.status === "ready" && ["csv", "xlsx"].includes(d.kind)
            ) && (
              <button
                onClick={() => setDashboardOpen(true)}
                className="flex items-center gap-1.5 rounded-pill border border-line bg-canvas px-3 py-1 text-[12px] text-ink transition-colors hover:bg-soft"
              >
                <BarChart3 className="h-3.5 w-3.5 text-accent" /> Insights
              </button>
            )}
            <button
              onClick={() => setTranscriptOpen(true)}
              className="flex items-center gap-1.5 rounded-pill border border-line bg-canvas px-3 py-1 text-[12px] text-ink transition-colors hover:bg-soft"
            >
              <AudioLines className="h-3.5 w-3.5 text-accent" /> Transcript
              {voiceTurns.length > 0 && (
                <span className="rounded-full bg-soft px-1.5 text-[10px] text-secondary">
                  {voiceTurns.length}
                </span>
              )}
            </button>
            <div className="flex items-center gap-1.5 rounded-pill bg-soft px-3 py-1 text-[12px] text-secondary">
              <Sparkles className="h-3 w-3 text-accent" /> GPT-5.6 and Codex
            </div>
          </div>
        </header>

        <AnimatePresence>
          {notice && (
            <motion.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="absolute left-1/2 top-16 z-20 -translate-x-1/2"
            >
              <div className="flex items-center gap-2 rounded-[10px] border border-line bg-canvas px-4 py-2.5 text-[13px] text-ink shadow-l">
                <AlertCircle className="h-4 w-4 shrink-0 text-warn" />
                {notice}
                <button
                  onClick={() => setNotice("")}
                  className="ml-2 text-muted transition-colors hover:text-ink"
                  aria-label="Dismiss"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        <div className="flex flex-1 overflow-hidden">
          {/* Conversation column */}
          <div className="flex flex-1 flex-col overflow-hidden">
            <div className="flex-1 overflow-y-auto">
              <div className="mx-auto w-full max-w-[760px] px-6 py-8">
                {empty ? (
                  <EmptyState onPick={(s) => send(s)} hasDocs={(bundle?.documents || []).length > 0} />
                ) : (
                  <Conversation messages={messages} live={live} />
                )}
              </div>
            </div>

            {/* Composer */}
            <div className="border-t border-line bg-canvas px-6 py-4">
              <div className="mx-auto flex w-full max-w-[760px] items-end gap-2 rounded-[16px] border border-field bg-canvas p-2 shadow-s focus-within:border-accent focus-within:ring-4 focus-within:ring-accent/10 transition-all">
                <textarea
                  ref={inputRef}
                  rows={1}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      send();
                    }
                  }}
                  placeholder="Ask your financial analyst anything..."
                  className="max-h-40 flex-1 resize-none bg-transparent px-2 py-2 text-[15px] text-ink outline-none placeholder:text-muted"
                />
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={() => send()}
                  disabled={!input.trim() || Boolean(live)}
                  className="flex h-9 w-9 items-center justify-center rounded-[10px] bg-ink text-white disabled:opacity-30"
                >
                  <ArrowUp className="h-4 w-4" />
                </motion.button>
              </div>
              <p className="mx-auto mt-2 max-w-[760px] text-center text-[11px] text-muted">
                Finance Copilot can make mistakes. Verify important figures.
              </p>
            </div>
          </div>

          {/* Right context panel */}
          <div className="hidden w-[340px] flex-col gap-4 overflow-y-auto border-l border-line bg-soft/40 p-4 xl:flex">
            <UploadZone
              documents={bundle?.documents || []}
              onUpload={handleUpload}
              onRemove={removeDoc}
              uploading={uploading}
            />
            <VoicePanel
              ref={voiceRef}
              projectId={activeId}
              documents={bundle?.documents || []}
              onArtifact={() => loadBundle(activeId)}
              onNotify={(t) => pushToast(t)}
              onNewTurn={addVoiceTurn}
            />
            <ArtifactBar
              artifacts={bundle?.artifacts || []}
              onGenerate={generate}
              onGeneratePack={generatePack}
              onDownload={download}
              generating={generating}
            />
          </div>
        </div>
      </main>

      <InsightsDashboard
        open={dashboardOpen}
        onClose={() => setDashboardOpen(false)}
        projectId={activeId}
        documents={bundle?.documents || []}
        onQuote={quoteToChat}
      />
      <TranscriptDrawer
        open={transcriptOpen}
        onClose={() => setTranscriptOpen(false)}
        turns={voiceTurns}
        live={voiceRef.current?.isLive}
        onStartVoice={() => voiceRef.current?.start()}
      />
      <Toaster
        toasts={toasts}
        onDismiss={dismissToast}
        onAction={(t) => {
          t.onAction?.();
          dismissToast(t.id);
        }}
      />
    </div>
  );
}

function EmptyState({ onPick, hasDocs }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: "easeOut" }}
      className="flex min-h-[52vh] flex-col items-center justify-center text-center"
    >
      <Logo variant="dark" showWordmark={false} className="scale-150" />
      <h1 className="mt-8" style={{ fontSize: 32, lineHeight: 1.2, fontWeight: 600 }}>
        A senior analyst, working alongside you.
      </h1>
      <p className="mt-3 max-w-md text-[16px] leading-relaxed text-secondary">
        {hasDocs
          ? "Your documents are ready. Ask a question or request a full analysis."
          : "Upload financial documents on the right, then ask anything. I read, calculate, and write the report."}
      </p>
      <div className="mt-8 grid w-full max-w-lg grid-cols-1 gap-2 sm:grid-cols-2">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            onClick={() => onPick(s)}
            className="rounded-[12px] border border-line bg-canvas p-3 text-left text-[14px] text-ink shadow-s transition-all hover:border-field hover:shadow-m"
          >
            {s}
          </button>
        ))}
      </div>
    </motion.div>
  );
}
