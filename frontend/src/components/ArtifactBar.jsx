import { motion, AnimatePresence } from "framer-motion";
import {
  FileDown,
  FileText,
  FileSpreadsheet,
  Table2,
  Layers,
  Loader2,
  Sparkles,
} from "lucide-react";

// Compact panel of generated deliverables plus quick generate actions. Every
// output becomes an artifact, in keeping with the product principle. One
// analysis drives four board ready formats: PDF report, Word memo, Excel model,
// and CSV data, so the user can hand any of them to a different audience.
const FORMATS = [
  { kind: "report_pdf", label: "Report", sub: "PDF", Icon: FileText },
  { kind: "memo_docx", label: "Memo", sub: "Word", Icon: FileText },
  { kind: "model_xlsx", label: "Model", sub: "Excel", Icon: FileSpreadsheet },
  { kind: "data_csv", label: "Data", sub: "CSV", Icon: Table2 },
];

const KIND_LABEL = {
  report_pdf: "PDF report",
  memo_docx: "Word document",
  model_xlsx: "Excel model",
  data_csv: "CSV data",
};

const KIND_ICON = {
  report_pdf: FileText,
  memo_docx: FileText,
  model_xlsx: FileSpreadsheet,
  data_csv: Table2,
};

export default function ArtifactBar({
  artifacts,
  onGenerate,
  onGeneratePack,
  onDownload,
  generating,
}) {
  return (
    <div className="rounded-[12px] border border-line bg-canvas p-4 shadow-s">
      <div className="mb-3 flex items-center gap-2">
        <Sparkles className="h-4 w-4 text-accent" />
        <span className="text-[14px] font-500 text-ink" style={{ fontWeight: 500 }}>
          Deliverables
        </span>
      </div>

      {/* One click full package, then the individual formats. */}
      <button
        disabled={generating}
        onClick={onGeneratePack}
        className="mb-2 flex w-full items-center justify-center gap-2 rounded-[8px] bg-accent px-3 py-2.5 text-[13px] font-500 text-white transition-colors hover:bg-accent-dark disabled:opacity-40"
        style={{ fontWeight: 500 }}
      >
        {generating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Layers className="h-3.5 w-3.5" />}
        Generate full pack
      </button>

      <div className="grid grid-cols-2 gap-2">
        {FORMATS.map(({ kind, label, sub, Icon }) => (
          <button
            key={kind}
            disabled={generating}
            onClick={() => onGenerate(kind)}
            className="flex items-center justify-center gap-2 rounded-[8px] border border-line px-3 py-2.5 text-[13px] font-500 text-ink transition-colors hover:bg-soft disabled:opacity-40"
            style={{ fontWeight: 500 }}
          >
            <Icon className="h-3.5 w-3.5 text-secondary" />
            {label}
            <span className="text-[10px] uppercase text-muted">{sub}</span>
          </button>
        ))}
      </div>

      <div className="mt-3 space-y-2">
        <AnimatePresence>
          {artifacts.map((a) => {
            const Icon = KIND_ICON[a.kind] || FileText;
            return (
              <motion.button
                key={a.id}
                onClick={() => onDownload(a)}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex w-full items-center gap-3 rounded-[10px] border border-line p-2.5 text-left transition-colors hover:bg-soft"
              >
                <div className="flex h-8 w-8 items-center justify-center rounded-[6px] bg-soft">
                  <Icon className="h-4 w-4 text-secondary" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="truncate text-[13px] text-ink">{a.title}</div>
                  <div className="text-[11px] uppercase text-muted">
                    {KIND_LABEL[a.kind] || "Document"}
                  </div>
                </div>
                <FileDown className="h-4 w-4 shrink-0 text-muted" />
              </motion.button>
            );
          })}
        </AnimatePresence>
        {artifacts.length === 0 && (
          <p className="text-[12px] leading-relaxed text-muted">
            Generate a board ready report, memo, Excel model, or CSV from your analysis.
          </p>
        )}
      </div>
    </div>
  );
}
