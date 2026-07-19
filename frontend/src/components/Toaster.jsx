import { motion, AnimatePresence } from "framer-motion";
import { CheckCircle2, Info, X, FileDown } from "lucide-react";

// Non blocking notifications, stacked bottom right. Used to tell the user when a
// document has finished generating, including documents produced by the analyst
// in chat or by voice, which otherwise complete without the user watching the
// Deliverables panel.
const ICONS = {
  success: CheckCircle2,
  info: Info,
  file: FileDown,
};

export default function Toaster({ toasts, onDismiss, onAction }) {
  return (
    <div className="pointer-events-none fixed bottom-5 right-5 z-50 flex w-[340px] flex-col gap-2">
      <AnimatePresence>
        {toasts.map((t) => {
          const Icon = ICONS[t.kind] || Info;
          return (
            <motion.div
              key={t.id}
              layout
              initial={{ opacity: 0, x: 40, scale: 0.96 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 40, scale: 0.96 }}
              transition={{ duration: 0.22, ease: "easeOut" }}
              className="pointer-events-auto flex items-start gap-3 rounded-[12px] border border-line bg-canvas p-3.5 shadow-l"
            >
              <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-[8px] bg-accent/10">
                <Icon className="h-4 w-4 text-accent" />
              </div>
              <div className="min-w-0 flex-1">
                {t.title && (
                  <div className="text-[13px] font-600 text-ink" style={{ fontWeight: 600 }}>
                    {t.title}
                  </div>
                )}
                <div className="text-[13px] leading-snug text-secondary">{t.message}</div>
                {t.action && (
                  <button
                    onClick={() => onAction?.(t)}
                    className="mt-1.5 text-[12px] font-500 text-accent hover:underline"
                    style={{ fontWeight: 500 }}
                  >
                    {t.action.label}
                  </button>
                )}
              </div>
              <button
                onClick={() => onDismiss(t.id)}
                className="text-muted transition-colors hover:text-ink"
                aria-label="Dismiss"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </motion.div>
          );
        })}
      </AnimatePresence>
    </div>
  );
}
