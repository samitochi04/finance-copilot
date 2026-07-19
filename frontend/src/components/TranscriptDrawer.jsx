import { motion, AnimatePresence } from "framer-motion";
import { X, Copy, Check, Mic, AudioLines } from "lucide-react";
import { useState } from "react";

// A slide over that shows the voice conversation for the current analysis, so
// the user, or a colleague, can read back what was said. It is opened from the
// header and stays out of the way otherwise, keeping the main conversation
// uncluttered. When there is no voice yet, it offers to start one.
export default function TranscriptDrawer({ open, onClose, turns, onStartVoice, live }) {
  const [copied, setCopied] = useState(false);

  function copyAll() {
    const text = turns
      .map((t) => `${t.role === "user" ? "You" : "Analyst"}: ${t.text}`)
      .join("\n");
    navigator.clipboard?.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          className="fixed inset-0 z-40 bg-ink/20"
        >
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "tween", duration: 0.25, ease: "easeOut" }}
            onClick={(e) => e.stopPropagation()}
            className="absolute right-0 top-0 flex h-full w-[380px] max-w-[90vw] flex-col border-l border-line bg-canvas shadow-l"
          >
            <div className="flex items-center justify-between border-b border-line px-4 py-3">
              <div className="flex items-center gap-2">
                <AudioLines className="h-4 w-4 text-accent" />
                <span className="text-[14px] font-600 text-ink" style={{ fontWeight: 600 }}>
                  Voice transcript
                </span>
                {live && (
                  <span className="flex items-center gap-1 text-[11px] text-accent">
                    <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent" /> live
                  </span>
                )}
              </div>
              <div className="flex items-center gap-1">
                {turns.length > 0 && (
                  <button
                    onClick={copyAll}
                    className="flex items-center gap-1 rounded-[6px] px-2 py-1 text-[12px] text-muted hover:bg-soft hover:text-ink"
                  >
                    {copied ? <Check className="h-3 w-3 text-accent" /> : <Copy className="h-3 w-3" />}
                    {copied ? "Copied" : "Copy"}
                  </button>
                )}
                <button
                  onClick={onClose}
                  className="rounded-[6px] p-1.5 text-muted hover:bg-soft hover:text-ink"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto px-4 py-4">
              {turns.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center text-center">
                  <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-soft">
                    <Mic className="h-5 w-5 text-muted" />
                  </div>
                  <p className="text-[14px] text-secondary">
                    No voice conversation in this analysis yet.
                  </p>
                  <p className="mt-1 max-w-[240px] text-[12px] text-muted">
                    Start one and every turn will be captured here for you or a colleague to read back.
                  </p>
                  <button
                    onClick={() => {
                      onStartVoice?.();
                      onClose();
                    }}
                    className="mt-4 flex items-center gap-2 rounded-[8px] bg-accent px-4 py-2 text-[13px] font-500 text-white transition-colors hover:bg-accent-dark"
                    style={{ fontWeight: 500 }}
                  >
                    <Mic className="h-3.5 w-3.5" /> Talk to analyst
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  {turns.map((t, i) => (
                    <div key={i} className="flex flex-col">
                      <span
                        className={`mb-0.5 text-[11px] font-600 uppercase tracking-wide ${
                          t.role === "user" ? "text-muted" : "text-accent"
                        }`}
                        style={{ fontWeight: 600 }}
                      >
                        {t.role === "user" ? "You" : "Analyst"}
                      </span>
                      <span className="text-[13px] leading-relaxed text-ink">{t.text}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
