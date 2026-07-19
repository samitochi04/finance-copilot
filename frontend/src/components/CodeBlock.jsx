import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Code2, ChevronDown, Copy, Check, Calculator } from "lucide-react";

// Shows the Python that Codex wrote to compute the answer, and its printed
// output, as a collapsible block attached to an assistant message. This keeps
// the arithmetic auditable in the chat history the way a coding assistant shows
// its work, not just in the live timeline that disappears after the run.
export default function CodeBlock({ code, output }) {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState("code");
  const [copied, setCopied] = useState(false);

  if (!code && !output) return null;
  const active = tab === "code" ? code : output;

  function copy() {
    navigator.clipboard?.writeText(active || "");
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div className="mt-3 overflow-hidden rounded-[10px] border border-line">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center gap-2 bg-soft/60 px-3 py-2 text-[12px] font-500 text-secondary transition-colors hover:bg-soft"
        style={{ fontWeight: 500 }}
      >
        <Code2 className="h-3.5 w-3.5 text-accent" />
        Analysis code
        <span className="text-muted">Python, run to verify every figure</span>
        <ChevronDown
          className={`ml-auto h-3.5 w-3.5 transition-transform ${open ? "rotate-180" : ""}`}
        />
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25, ease: [0.4, 0, 0.2, 1] }}
            className="overflow-hidden"
          >
            <div className="flex items-center gap-1 border-t border-line bg-canvas px-2 py-1.5">
              {code && (
                <TabButton active={tab === "code"} onClick={() => setTab("code")} icon={Code2}>
                  code
                </TabButton>
              )}
              {output && (
                <TabButton active={tab === "output"} onClick={() => setTab("output")} icon={Calculator}>
                  output
                </TabButton>
              )}
              <button
                onClick={copy}
                className="ml-auto flex items-center gap-1 rounded-[6px] px-2 py-1 text-[11px] text-muted transition-colors hover:bg-soft hover:text-ink"
              >
                {copied ? <Check className="h-3 w-3 text-accent" /> : <Copy className="h-3 w-3" />}
                {copied ? "Copied" : "Copy"}
              </button>
            </div>
            <pre className="max-h-80 overflow-auto bg-ink px-4 py-3 text-[12px] leading-relaxed text-white/90">
              <code className="whitespace-pre font-mono">{active}</code>
            </pre>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function TabButton({ active, onClick, icon: Icon, children }) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-1 rounded-[6px] px-2 py-1 text-[11px] transition-colors ${
        active ? "bg-ink text-white" : "text-secondary hover:bg-soft"
      }`}
    >
      <Icon className="h-3 w-3" />
      {children}
    </button>
  );
}
