import { motion, AnimatePresence } from "framer-motion";
import { AlertTriangle, Calculator, Check, ChevronDown, Code2, Loader2 } from "lucide-react";
import { useState } from "react";

// Vertical, minimal timeline of the agent's visible workflow. Completed steps
// fade in with a checkmark. Code and calculation steps can expand to reveal the
// generated Python and its printed output (progressive disclosure).
export default function AgentTimeline({ steps, code, calc }) {
  if (!steps.length) return null;
  return (
    <div className="rounded-[12px] border border-line bg-soft/60 p-4">
      <div className="mb-3 text-[12px] uppercase tracking-wider text-muted">Agent workflow</div>
      <div className="relative pl-1">
        {steps.map((step, i) => (
          <TimelineRow
            key={step.id || i}
            step={step}
            isLast={i === steps.length - 1}
            code={step.kind === "code" ? code : null}
            calc={step.kind === "calc" ? calc : null}
          />
        ))}
      </div>
    </div>
  );
}

function TimelineRow({ step, isLast, code, calc }) {
  const [open, setOpen] = useState(false);
  const done = step.status === "done";
  const running = step.status === "running";
  const failed = step.status === "failed";
  const expandable = Boolean(code || calc);

  return (
    <div className="relative flex gap-3 pb-1">
      <div className="flex flex-col items-center">
        <motion.div
          initial={false}
          animate={{
            backgroundColor: done ? "#10A37F" : "#FFFFFF",
            borderColor: done ? "#10A37F" : failed ? "#D97706" : running ? "#10A37F" : "#E5E5E5",
          }}
          className="flex h-5 w-5 items-center justify-center rounded-full border"
        >
          {done ? (
            <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }}>
              <Check className="h-3 w-3 text-white" />
            </motion.span>
          ) : failed ? (
            <AlertTriangle className="h-3 w-3 text-warn" />
          ) : running ? (
            <Loader2 className="h-3 w-3 animate-spin text-accent" />
          ) : (
            <span className="h-1.5 w-1.5 rounded-full bg-line" />
          )}
        </motion.div>
        {!isLast && <div className="w-px flex-1 bg-line" style={{ minHeight: 18 }} />}
      </div>

      <div className="flex-1 pb-3">
        <div className="flex items-center gap-2">
          <span className={`text-[14px] ${done || running || failed ? "text-ink" : "text-muted"}`}>
            {step.label}
          </span>
          {expandable && done && (
            <button
              onClick={() => setOpen((v) => !v)}
              className="flex items-center gap-1 rounded-pill bg-canvas px-2 py-0.5 text-[11px] text-secondary hover:text-ink"
            >
              {code ? <Code2 className="h-3 w-3" /> : <Calculator className="h-3 w-3" />}
              {code ? "code" : "output"}
              <ChevronDown className={`h-3 w-3 transition-transform ${open ? "rotate-180" : ""}`} />
            </button>
          )}
        </div>
        <AnimatePresence>
          {open && (
            <motion.pre
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.2 }}
              className="mt-2 overflow-x-auto rounded-[8px] bg-ink p-3 text-[12px] leading-relaxed text-white/90"
            >
              <code>{code || calc}</code>
            </motion.pre>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
