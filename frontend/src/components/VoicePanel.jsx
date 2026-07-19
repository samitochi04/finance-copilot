import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Mic, MicOff, Loader2, AudioLines, FileCheck2 } from "lucide-react";
import { api } from "../lib/api.js";

// Real time voice over WebRTC straight to the OpenAI Realtime endpoint. The
// browser gets a short lived ephemeral key from our backend, so the main API key
// never reaches the client. Three things make this more than a novelty:
//
//  1. Grounding. The session is minted with the project's extracted financial
//     data injected into the analyst's instructions, so it answers questions
//     about an attached file instead of asking the user to attach it.
//  2. Action. The analyst can call a generate_document tool mid conversation.
//     We handle the function call here and produce the deliverable through the
//     normal API, then hand the result back so it can confirm out loud.
//  3. Transcript. Each turn is reported upward so the workspace can persist it
//     and show it in the Transcript panel, for readback or a colleague.
//
// The parent can also trigger a call imperatively through the ref, which is how
// the "Talk to analyst" button in the empty transcript panel starts a session.
const VoicePanel = forwardRef(function VoicePanel(
  { projectId, documents = [], onArtifact, onNotify, onNewTurn },
  ref
) {
  const [state, setState] = useState("idle"); // idle, connecting, live, error
  const [error, setError] = useState("");
  const [grounded, setGrounded] = useState([]);
  const [turnCount, setTurnCount] = useState(0);
  const pcRef = useRef(null);
  const dcRef = useRef(null);
  const streamRef = useRef(null);
  const audioRef = useRef(null);
  const lastUserTurn = useRef("");
  const recentCalls = useRef([]); // dedupe repeated tool calls

  const readyDocs = documents.filter((d) => d.status === "ready");
  const readySignature = readyDocs.map((d) => d.id).join(",");

  useImperativeHandle(ref, () => ({ start, isLive: state === "live" }));

  useEffect(() => {
    if (state === "live") {
      teardown();
      setState("idle");
      setError("Documents changed. Reconnect to analyze the new files.");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readySignature]);

  async function start() {
    if (state === "connecting" || state === "live") return;
    setState("connecting");
    setError("");
    setTurnCount(0);
    try {
      const session = await api.voiceSession(projectId);
      const ephemeral = session?.client_secret;
      if (!ephemeral) throw new Error("No realtime key returned");
      setGrounded(session.grounded_documents || []);

      const pc = new RTCPeerConnection();
      pcRef.current = pc;
      pc.ontrack = (e) => {
        audioRef.current.srcObject = e.streams[0];
      };

      const mic = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = mic;
      mic.getTracks().forEach((track) => pc.addTrack(track, mic));

      const dc = pc.createDataChannel("oai-events");
      dcRef.current = dc;
      dc.onmessage = (e) => handleRealtimeEvent(e.data);
      // Belt and suspenders: enable input transcription over the data channel
      // too, so user turns are transcribed even if the session mint did not
      // carry the setting for this API version.
      dc.onopen = () => {
        try {
          dc.send(
            JSON.stringify({
              type: "session.update",
              session: { audio: { input: { transcription: { model: "whisper-1" } } } },
            })
          );
        } catch {
          /* ignore */
        }
      };

      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);

      const base = session.webrtc_url || "https://api.openai.com/v1/realtime";
      const url = `${base}?model=${encodeURIComponent(session.model)}`;
      const resp = await fetch(url, {
        method: "POST",
        body: offer.sdp,
        headers: { Authorization: `Bearer ${ephemeral}`, "Content-Type": "application/sdp" },
      });
      if (!resp.ok) throw new Error(`Realtime handshake failed (${resp.status})`);
      await pc.setRemoteDescription({ type: "answer", sdp: await resp.text() });
      setState("live");
    } catch (err) {
      teardown();
      setError(err.message);
      setState("error");
    }
  }

  function reportTurn(role, text) {
    if (!text || !text.trim()) return;
    if (role === "user") lastUserTurn.current = text.trim();
    setTurnCount((n) => n + 1);
    onNewTurn?.({ role, text: text.trim() });
  }

  async function handleRealtimeEvent(raw) {
    let msg;
    try {
      msg = JSON.parse(raw);
    } catch {
      return;
    }
    const type = msg.type || "";
    const text = msg.transcript || msg.text || "";
    if (type.includes("input_audio_transcription") && type.endsWith("completed") && text) {
      reportTurn("user", text);
    } else if (
      (type === "response.audio_transcript.done" ||
        type === "response.output_audio_transcript.done") &&
      text
    ) {
      reportTurn("assistant", text);
    } else if (
      type === "response.function_call_arguments.done" ||
      (type === "response.output_item.done" && msg.item?.type === "function_call")
    ) {
      const name = msg.name || msg.item?.name;
      const callId = msg.call_id || msg.item?.call_id;
      const argsRaw = msg.arguments || msg.item?.arguments || "{}";
      if (name === "generate_document") await runGenerateTool(argsRaw, callId);
    }
  }

  async function runGenerateTool(argsRaw, callId) {
    let args = {};
    try {
      args = JSON.parse(argsRaw);
    } catch {
      args = {};
    }
    const kinds = Array.isArray(args.kinds) && args.kinds.length ? args.kinds : ["report_pdf"];
    const scope = args.scope || null;

    // Dedupe: ignore an identical call within a few seconds, which is how the
    // model sometimes retries and produced duplicate documents before.
    const sig = JSON.stringify({ kinds: [...kinds].sort(), scope });
    const now = Date.now();
    recentCalls.current = recentCalls.current.filter((c) => now - c.t < 8000);
    if (recentCalls.current.some((c) => c.sig === sig)) return;
    recentCalls.current.push({ sig, t: now });

    onNotify?.({
      kind: "info",
      title: "Working on it",
      message: `Generating ${kinds.length} document${kinds.length > 1 ? "s" : ""}${scope ? ` for ${scope}` : ""}...`,
    });
    let ok = true;
    try {
      const made = await api.generatePack(projectId, {
        kinds,
        scope,
        subject: lastUserTurn.current || undefined,
      });
      onArtifact?.(made);
      onNotify?.({
        kind: "file",
        title: "Document ready",
        message: `${made.map((m) => m.title).join(", ")} added to Deliverables.`,
      });
    } catch (err) {
      ok = false;
      onNotify?.({ kind: "info", title: "Could not generate", message: err.message });
    }
    const dc = dcRef.current;
    if (dc && dc.readyState === "open" && callId) {
      dc.send(
        JSON.stringify({
          type: "conversation.item.create",
          item: { type: "function_call_output", call_id: callId, output: JSON.stringify({ success: ok }) },
        })
      );
      dc.send(JSON.stringify({ type: "response.create" }));
    }
  }

  function teardown() {
    try {
      dcRef.current?.close();
    } catch {
      /* ignore */
    }
    dcRef.current = null;
    pcRef.current?.close();
    pcRef.current = null;
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
  }

  function stop() {
    teardown();
    setState("idle");
    setError("");
  }

  useEffect(() => teardown, []);

  const live = state === "live";
  return (
    <div className="rounded-[12px] border border-line bg-canvas p-4 shadow-s">
      <audio ref={audioRef} autoPlay className="hidden" />
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <AudioLines className={`h-4 w-4 ${live ? "text-accent" : "text-secondary"}`} />
          <span className="text-[14px] font-500 text-ink" style={{ fontWeight: 500 }}>
            Voice analyst
          </span>
        </div>
        <AnimatePresence>
          {live && (
            <motion.span
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="flex items-center gap-1.5 text-[12px] text-accent"
            >
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent" /> Live
            </motion.span>
          )}
        </AnimatePresence>
      </div>

      {readyDocs.length > 0 ? (
        <div className="mt-2 flex items-center gap-1.5 text-[12px] text-secondary">
          <FileCheck2 className="h-3.5 w-3.5 text-accent" />
          {live && grounded.length > 0
            ? `Analyzing ${grounded.length} document${grounded.length > 1 ? "s" : ""} by voice`
            : `${readyDocs.length} document${readyDocs.length > 1 ? "s" : ""} ready to discuss aloud`}
        </div>
      ) : (
        <p className="mt-2 text-[12px] text-muted">
          Upload a file to analyze it by voice, or just ask a general question.
        </p>
      )}

      <button
        onClick={live ? stop : start}
        disabled={state === "connecting"}
        className={`mt-3 flex h-11 w-full items-center justify-center gap-2 rounded-[8px] text-[14px] font-500 transition-colors ${
          live ? "bg-error/10 text-error hover:bg-error/15" : "bg-soft text-ink hover:bg-line/50"
        }`}
        style={{ fontWeight: 500 }}
      >
        {state === "connecting" ? (
          <><Loader2 className="h-4 w-4 animate-spin" /> Connecting...</>
        ) : live ? (
          <><MicOff className="h-4 w-4" /> End conversation</>
        ) : (
          <><Mic className="h-4 w-4" /> Talk to your analyst</>
        )}
      </button>
      {live && (
        <p className="mt-2 text-center text-[11px] text-muted">
          Try: "Prepare a sales report for Germany". {turnCount > 0 ? `Transcript up top (${turnCount}).` : "Transcript is saved up top."}
        </p>
      )}
      {error && <p className="mt-2 text-[12px] text-muted">{error}</p>}
    </div>
  );
});

export default VoicePanel;
