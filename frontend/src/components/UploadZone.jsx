import { useCallback, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { UploadCloud, FileSpreadsheet, FileText, File, Loader2, X, CheckCircle2 } from "lucide-react";

const ICONS = { pdf: FileText, xlsx: FileSpreadsheet, csv: FileSpreadsheet, pptx: File };

export default function UploadZone({ documents, onUpload, onRemove, uploading }) {
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef(null);

  const handleFiles = useCallback(
    (files) => {
      for (const file of files) onUpload(file);
    },
    [onUpload]
  );

  return (
    <div>
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        className={`cursor-pointer rounded-[20px] border border-dashed p-8 text-center transition-all duration-250 ${
          dragging ? "border-accent bg-accent/[0.03]" : "border-line bg-soft hover:border-field"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.xlsx,.csv,.pptx"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-canvas shadow-s">
          <UploadCloud className={`h-5 w-5 ${dragging ? "text-accent" : "text-secondary"}`} />
        </div>
        <p className="mt-4 text-[15px] font-500 text-ink" style={{ fontWeight: 500 }}>
          Drop financial documents here
        </p>
        <p className="mt-1 text-[13px] text-muted">PDF, XLSX, CSV, PPTX up to 40MB</p>
      </div>

      <div className="mt-3 space-y-2">
        <AnimatePresence>
          {documents.map((doc) => {
            const Icon = ICONS[doc.kind] || File;
            return (
              <motion.div
                key={doc.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, height: 0 }}
                transition={{ duration: 0.25, ease: "easeOut" }}
                className="group flex items-center gap-3 rounded-[12px] border border-line bg-canvas p-3 shadow-s"
              >
                <div className="flex h-9 w-9 items-center justify-center rounded-[8px] bg-soft">
                  <Icon className="h-4 w-4 text-secondary" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="truncate text-[14px] text-ink">{doc.filename}</div>
                  <div className="truncate text-[12px] text-muted">
                    {doc.status === "ready" ? doc.summary || "Ready" : "Reading document..."}
                  </div>
                </div>
                {doc.status === "ready" ? (
                  <CheckCircle2 className="h-4 w-4 text-accent" />
                ) : (
                  <Loader2 className="h-4 w-4 animate-spin text-muted" />
                )}
                <button
                  onClick={() => onRemove(doc.id)}
                  className="rounded-[6px] p-1 text-muted opacity-0 transition-opacity hover:bg-soft hover:text-ink group-hover:opacity-100"
                >
                  <X className="h-4 w-4" />
                </button>
              </motion.div>
            );
          })}
        </AnimatePresence>
        {uploading && (
          <div className="flex items-center gap-2 px-1 text-[13px] text-muted">
            <Loader2 className="h-3.5 w-3.5 animate-spin" /> Uploading and extracting...
          </div>
        )}
      </div>
    </div>
  );
}
