import { useEffect, useMemo, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  X,
  Quote,
  Download,
  FileSpreadsheet,
  Palette,
  Filter,
  Loader2,
  BarChart3,
} from "lucide-react";
import { api } from "../lib/api.js";

// A live, interactive dashboard per uploaded file, in the spirit of a mini
// business intelligence tool. The heavy lifting (detecting dimensions, the value
// field, the date field, and shipping a capped record set) happens on the
// backend at upload, so opening this is instant. All filtering and aggregation
// is recomputed here in the browser, so toggling a region or month updates every
// KPI and chart immediately. Any figure can be quoted straight into the
// conversation for the analyst to act on.

const THEMES = {
  Emerald: { accent: "#10A37F", grid: "#E5E5E5" },
  Indigo: { accent: "#4F46E5", grid: "#E5E5E5" },
  Amber: { accent: "#D97706", grid: "#E5E5E5" },
  Slate: { accent: "#334155", grid: "#E5E5E5" },
  Rose: { accent: "#E11D48", grid: "#E5E5E5" },
};

function fmtCurrency(v) {
  if (v == null || isNaN(v)) return "0";
  const a = Math.abs(v);
  if (a >= 1e9) return `$${(v / 1e9).toFixed(2)}B`;
  if (a >= 1e6) return `$${(v / 1e6).toFixed(2)}M`;
  if (a >= 1e3) return `$${(v / 1e3).toFixed(1)}K`;
  return `$${v.toFixed(0)}`;
}
function fmtInt(v) {
  return (v || 0).toLocaleString();
}

export default function InsightsDashboard({ open, onClose, projectId, documents, onQuote }) {
  const tabular = documents.filter((d) => d.status === "ready");
  const [activeDoc, setActiveDoc] = useState(null);
  const [cache, setCache] = useState({}); // docId -> insights | null
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState({}); // dim -> Set(values)
  const [breakdownDim, setBreakdownDim] = useState(null);
  const [themeName, setThemeName] = useState("Emerald");
  const theme = THEMES[themeName];

  // Pick a default document when opened.
  useEffect(() => {
    if (open && tabular.length && !activeDoc) setActiveDoc(tabular[0].id);
    if (!open) return;
    // Close on Escape.
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, tabular.length]);

  // Load insights for the active document (cached).
  useEffect(() => {
    if (!open || !activeDoc) return;
    if (cache[activeDoc] !== undefined) return;
    let cancelled = false;
    setLoading(true);
    api
      .documentInsights(projectId, activeDoc)
      .then((res) => {
        if (cancelled) return;
        setCache((c) => ({ ...c, [activeDoc]: res.available ? res.insights : null }));
      })
      .catch(() => !cancelled && setCache((c) => ({ ...c, [activeDoc]: null })))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [open, activeDoc, projectId, cache]);

  // Reset filters when the document changes.
  useEffect(() => {
    setFilters({});
    const ins = cache[activeDoc];
    if (ins) {
      const dims = Object.keys(ins.dimensions || {});
      setBreakdownDim(dims[0] || null);
    }
  }, [activeDoc, cache]);

  const insights = activeDoc ? cache[activeDoc] : null;

  // Reactive filtering + aggregation.
  const view = useMemo(() => {
    if (!insights) return null;
    const valueField = insights.value_field;
    const profitField = insights.profit_field;
    const records = insights.records || [];
    const active = Object.entries(filters).filter(([, set]) => set && set.size);
    const filtered = records.filter((r) =>
      active.every(([dim, set]) => set.has(String(r[dim])))
    );

    const sum = (field) =>
      filtered.reduce((acc, r) => acc + (Number(r[field]) || 0), 0);
    const totalValue = valueField ? sum(valueField) : 0;
    const totalProfit = profitField ? sum(profitField) : 0;

    const kpis = [];
    kpis.push({ label: "Records", raw: filtered.length, fmt: "int" });
    if (valueField) {
      kpis.push({ label: insights.value_label, raw: totalValue, fmt: "currency" });
      kpis.push({
        label: `Avg ${insights.value_label}`,
        raw: filtered.length ? totalValue / filtered.length : 0,
        fmt: "currency",
      });
    }
    if (profitField && profitField !== valueField) {
      kpis.push({ label: "Gross Profit", raw: totalProfit, fmt: "currency" });
      if (totalValue) {
        kpis.push({
          label: "Gross Margin",
          raw: (100 * totalProfit) / totalValue,
          fmt: "percent",
        });
      }
    }

    const groupSum = (dim) => {
      const map = new Map();
      for (const r of filtered) {
        const k = String(r[dim] ?? "");
        if (!k) continue;
        map.set(k, (map.get(k) || 0) + (Number(r[valueField]) || 0));
      }
      return [...map.entries()]
        .map(([key, value]) => ({ key, value }))
        .sort((a, b) => b.value - a.value);
    };

    const breakdown = breakdownDim ? groupSum(breakdownDim).slice(0, 12) : [];
    const hasMonth = (insights.dimensions || {}).Month;
    const trend = hasMonth
      ? groupSum("Month").sort((a, b) => a.key.localeCompare(b.key))
      : [];

    return { filtered, kpis, breakdown, trend, valueField };
  }, [insights, filters, breakdownDim]);

  function toggleFilter(dim, value) {
    setFilters((f) => {
      const set = new Set(f[dim] || []);
      if (set.has(value)) set.delete(value);
      else set.add(value);
      return { ...f, [dim]: set };
    });
  }
  function clearFilters() {
    setFilters({});
  }

  const activeFilterText = useMemo(() => {
    const parts = Object.entries(filters)
      .filter(([, s]) => s && s.size)
      .map(([dim, s]) => `${dim}: ${[...s].join(", ")}`);
    return parts.join("; ");
  }, [filters]);

  function quote(text) {
    const doc = tabular.find((d) => d.id === activeDoc);
    const prefix = doc ? `From ${doc.filename}` : "From the data";
    const scope = activeFilterText ? ` (filtered by ${activeFilterText})` : "";
    onQuote(`${prefix}${scope}: ${text}`);
  }

  function exportCsv() {
    if (!insights || !view) return;
    const fields = insights.record_fields || Object.keys(view.filtered[0] || {});
    const uniq = [...new Set(fields)];
    const lines = [uniq.join(",")];
    for (const r of view.filtered) {
      lines.push(uniq.map((f) => csvCell(r[f])).join(","));
    }
    downloadBlob(lines.join("\n"), "text/csv", "insights-filtered.csv");
  }

  function exportExcel() {
    // A simple, dependency free path: an HTML table saved with the Excel mime
    // type opens natively in Excel with formatting intact.
    if (!insights || !view) return;
    const fields = [...new Set(insights.record_fields || Object.keys(view.filtered[0] || {}))];
    const head = fields.map((f) => `<th>${esc(f)}</th>`).join("");
    const rows = view.filtered
      .map((r) => `<tr>${fields.map((f) => `<td>${esc(r[f])}</td>`).join("")}</tr>`)
      .join("");
    const html = `<table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table>`;
    downloadBlob(html, "application/vnd.ms-excel", "insights-filtered.xls");
  }

  if (!open) return null;

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-40 bg-ink/30 backdrop-blur-sm"
        onClick={onClose}
      >
        <motion.div
          initial={{ opacity: 0, y: 20, scale: 0.99 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 20, scale: 0.99 }}
          transition={{ duration: 0.25, ease: "easeOut" }}
          onClick={(e) => e.stopPropagation()}
          style={{ "--dash-accent": theme.accent }}
          className="absolute inset-4 mx-auto flex max-w-[1200px] flex-col overflow-hidden rounded-[16px] border border-line bg-canvas shadow-l md:inset-8"
        >
          {/* Header */}
          <div className="flex items-center justify-between border-b border-line px-5 py-3">
            <div className="flex items-center gap-2">
              <BarChart3 className="h-4 w-4" style={{ color: theme.accent }} />
              <span className="text-[15px] font-600 text-ink" style={{ fontWeight: 600 }}>
                Insights dashboard
              </span>
            </div>
            <div className="flex items-center gap-2">
              <ThemePicker themeName={themeName} onPick={setThemeName} />
              <button onClick={exportCsv} className="dash-btn" title="Export filtered data as CSV">
                <Download className="h-3.5 w-3.5" /> CSV
              </button>
              <button onClick={exportExcel} className="dash-btn" title="Export filtered data for Excel">
                <FileSpreadsheet className="h-3.5 w-3.5" /> Excel
              </button>
              <button
                onClick={onClose}
                className="rounded-[8px] p-1.5 text-muted hover:bg-soft hover:text-ink"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* File tabs */}
          {tabular.length > 1 && (
            <div className="flex gap-1 overflow-x-auto border-b border-line px-5 py-2">
              {tabular.map((d) => (
                <button
                  key={d.id}
                  onClick={() => setActiveDoc(d.id)}
                  className={`whitespace-nowrap rounded-[8px] px-3 py-1.5 text-[13px] transition-colors ${
                    activeDoc === d.id
                      ? "bg-ink text-white"
                      : "text-secondary hover:bg-soft hover:text-ink"
                  }`}
                >
                  {d.filename}
                </button>
              ))}
            </div>
          )}

          <div className="flex-1 overflow-y-auto p-5">
            {loading && (
              <div className="flex h-full items-center justify-center text-secondary">
                <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Building the dashboard...
              </div>
            )}

            {!loading && !insights && (
              <div className="flex h-full flex-col items-center justify-center text-center text-secondary">
                <BarChart3 className="mb-3 h-8 w-8 text-line" />
                <p className="text-[14px]">
                  This file is not tabular, so there is no dashboard for it.
                </p>
                <p className="mt-1 text-[13px] text-muted">
                  Upload a CSV or spreadsheet to see live insights.
                </p>
              </div>
            )}

            {!loading && insights && view && (
              <div className="space-y-5">
                {/* KPI cards */}
                <motion.div layout className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
                  {view.kpis.map((k) => (
                    <motion.div
                      key={k.label}
                      layout
                      className="group relative rounded-[12px] border border-line bg-soft/40 p-3"
                    >
                      <div className="text-[11px] uppercase tracking-wide text-muted">
                        {k.label}
                      </div>
                      <div className="mt-1 text-[20px] font-600 text-ink" style={{ fontWeight: 600 }}>
                        <AnimatedValue raw={k.raw} fmt={k.fmt} />
                      </div>
                      <QuoteBtn onClick={() => quote(`${k.label} is ${formatKpi(k.raw, k.fmt)}`)} />
                    </motion.div>
                  ))}
                </motion.div>

                {/* Filters */}
                <div className="rounded-[12px] border border-line p-3">
                  <div className="mb-2 flex items-center justify-between">
                    <div className="flex items-center gap-1.5 text-[12px] font-500 text-secondary" style={{ fontWeight: 500 }}>
                      <Filter className="h-3.5 w-3.5" /> Filters
                    </div>
                    {activeFilterText && (
                      <button onClick={clearFilters} className="text-[12px] text-accent hover:underline">
                        Clear all
                      </button>
                    )}
                  </div>
                  <div className="space-y-2">
                    {Object.entries(insights.dimensions || {})
                      .slice(0, 4)
                      .map(([dim, meta]) => (
                        <div key={dim} className="flex flex-wrap items-center gap-1.5">
                          <span className="mr-1 w-24 shrink-0 text-[12px] text-muted">{dim}</span>
                          {meta.values.slice(0, 12).map((v) => {
                            const on = filters[dim]?.has(v);
                            return (
                              <button
                                key={v}
                                onClick={() => toggleFilter(dim, v)}
                                className="rounded-pill border px-2.5 py-1 text-[12px] transition-colors"
                                style={
                                  on
                                    ? { background: theme.accent, borderColor: theme.accent, color: "#fff" }
                                    : { borderColor: "#E5E5E5", color: "#6B6B6B" }
                                }
                              >
                                {v}
                              </button>
                            );
                          })}
                        </div>
                      ))}
                  </div>
                </div>

                {/* Charts */}
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <div className="rounded-[12px] border border-line p-4">
                    <div className="mb-3 flex items-center justify-between">
                      <span className="text-[13px] font-600 text-ink" style={{ fontWeight: 600 }}>
                        {insights.value_label} by
                      </span>
                      <select
                        value={breakdownDim || ""}
                        onChange={(e) => setBreakdownDim(e.target.value)}
                        className="rounded-[8px] border border-line bg-canvas px-2 py-1 text-[12px] text-ink outline-none"
                      >
                        {Object.keys(insights.dimensions || {}).map((d) => (
                          <option key={d} value={d}>
                            {d}
                          </option>
                        ))}
                      </select>
                    </div>
                    <BarChart data={view.breakdown} accent={theme.accent} onQuote={(row) =>
                      quote(`${breakdownDim} ${row.key} = ${fmtCurrency(row.value)}`)
                    } />
                  </div>

                  <div className="rounded-[12px] border border-line p-4">
                    <div className="mb-3 text-[13px] font-600 text-ink" style={{ fontWeight: 600 }}>
                      Trend over time
                    </div>
                    {view.trend.length > 1 ? (
                      <LineChart data={view.trend} accent={theme.accent} />
                    ) : (
                      <div className="flex h-[180px] items-center justify-center text-[13px] text-muted">
                        No date field detected for a trend.
                      </div>
                    )}
                  </div>
                </div>

                {/* Filtered record table */}
                <div className="rounded-[12px] border border-line">
                  <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
                    <span className="text-[13px] font-600 text-ink" style={{ fontWeight: 600 }}>
                      Rows ({view.filtered.length})
                    </span>
                    <button
                      onClick={() => quote(`the current filtered view of ${view.filtered.length} rows`)}
                      className="flex items-center gap-1 text-[12px] text-accent hover:underline"
                    >
                      <Quote className="h-3 w-3" /> Quote this view
                    </button>
                  </div>
                  <div className="max-h-[240px] overflow-auto">
                    <table className="w-full text-[12px]">
                      <thead className="sticky top-0 bg-soft">
                        <tr>
                          {[...new Set(insights.record_fields || [])].slice(0, 8).map((f) => (
                            <th key={f} className="px-3 py-2 text-left font-600 text-secondary" style={{ fontWeight: 600 }}>
                              {f}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {view.filtered.slice(0, 60).map((r, i) => (
                          <tr key={i} className="border-t border-line">
                            {[...new Set(insights.record_fields || [])].slice(0, 8).map((f) => (
                              <td key={f} className="px-3 py-1.5 text-ink">
                                {typeof r[f] === "number" ? r[f].toLocaleString() : r[f]}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
                {insights.capped && (
                  <p className="text-center text-[11px] text-muted">
                    Showing the first {insights.records.length} rows of {insights.row_count} for
                    interactivity. Totals in the analysis use every row.
                  </p>
                )}
              </div>
            )}
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}

function QuoteBtn({ onClick }) {
  return (
    <button
      onClick={onClick}
      title="Quote to the analyst"
      className="absolute right-2 top-2 rounded-[6px] p-1 text-muted opacity-0 transition-opacity hover:bg-canvas hover:text-accent group-hover:opacity-100"
    >
      <Quote className="h-3 w-3" />
    </button>
  );
}

function ThemePicker({ themeName, onPick }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="relative">
      <button onClick={() => setOpen((o) => !o)} className="dash-btn" title="Dashboard theme">
        <Palette className="h-3.5 w-3.5" /> {themeName}
      </button>
      {open && (
        <div className="absolute right-0 z-10 mt-1 w-36 rounded-[10px] border border-line bg-canvas p-1 shadow-l">
          {Object.entries(THEMES).map(([name, t]) => (
            <button
              key={name}
              onClick={() => {
                onPick(name);
                setOpen(false);
              }}
              className="flex w-full items-center gap-2 rounded-[6px] px-2 py-1.5 text-[13px] text-ink hover:bg-soft"
            >
              <span className="h-3 w-3 rounded-full" style={{ background: t.accent }} />
              {name}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function BarChart({ data, accent, onQuote }) {
  if (!data || !data.length) {
    return <div className="flex h-[180px] items-center justify-center text-[13px] text-muted">No data</div>;
  }
  const max = Math.max(...data.map((d) => d.value), 1);
  return (
    <motion.div layout className="space-y-1.5">
      <AnimatePresence initial={false}>
        {data.map((d) => (
          <motion.button
            key={d.key}
            layout
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.35, ease: [0.4, 0, 0.2, 1] }}
            onClick={() => onQuote(d)}
            className="group flex w-full items-center gap-2 text-left"
            title="Quote this figure"
          >
            <span className="w-28 shrink-0 truncate text-[12px] text-secondary">{d.key}</span>
            <span className="relative h-5 flex-1 overflow-hidden rounded-[4px] bg-soft">
              <motion.span
                className="absolute inset-y-0 left-0 rounded-[4px] group-hover:opacity-90"
                style={{ background: accent }}
                initial={false}
                animate={{ width: `${Math.max((d.value / max) * 100, 1)}%` }}
                transition={{ duration: 0.55, ease: [0.4, 0, 0.2, 1] }}
              />
            </span>
            <span className="w-16 shrink-0 text-right text-[11px] tabular-nums text-ink">
              <AnimatedValue raw={d.value} fmt="currency" />
            </span>
          </motion.button>
        ))}
      </AnimatePresence>
    </motion.div>
  );
}

function LineChart({ data, accent }) {
  const w = 480;
  const h = 180;
  const pad = 28;
  const max = Math.max(...data.map((d) => d.value), 1);
  const min = Math.min(...data.map((d) => d.value), 0);
  const span = max - min || 1;
  const step = (w - pad * 2) / Math.max(data.length - 1, 1);
  const pts = data.map((d, i) => [
    pad + i * step,
    h - pad - ((d.value - min) / span) * (h - pad * 2),
  ]);
  const path = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  const area = `${path} L${pts[pts.length - 1][0]},${h - pad} L${pts[0][0]},${h - pad} Z`;
  // Re-key on the data shape so the path morphs smoothly when filters change.
  const shapeKey = data.map((d) => `${d.key}:${Math.round(d.value)}`).join("|");
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full" style={{ maxHeight: 200 }}>
      <defs>
        <linearGradient id="fcArea" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={accent} stopOpacity="0.25" />
          <stop offset="100%" stopColor={accent} stopOpacity="0" />
        </linearGradient>
      </defs>
      <motion.path
        key={`area-${shapeKey}`}
        d={area}
        fill="url(#fcArea)"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.4, ease: [0.4, 0, 0.2, 1] }}
      />
      <motion.path
        key={`line-${shapeKey}`}
        d={path}
        fill="none"
        stroke={accent}
        strokeWidth="2"
        strokeLinejoin="round"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 0.6, ease: [0.4, 0, 0.2, 1] }}
      />
      {pts.map((p, i) => (
        <motion.g
          key={i}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4, delay: 0.15 }}
        >
          <circle cx={p[0]} cy={p[1]} r="3" fill={accent} />
          <text x={p[0]} y={h - 8} textAnchor="middle" fontSize="9" fill="#8A8A8A">
            {data[i].key}
          </text>
        </motion.g>
      ))}
    </svg>
  );
}

// A number that eases smoothly from its previous value to the next whenever a
// filter changes, so KPIs and bar labels update gradually rather than snapping.
function AnimatedValue({ raw, fmt }) {
  const [display, setDisplay] = useState(raw || 0);
  const fromRef = useRef(raw || 0);
  useEffect(() => {
    const from = fromRef.current;
    const to = raw || 0;
    if (from === to) {
      setDisplay(to);
      return undefined;
    }
    const start = performance.now();
    const dur = 550;
    let frame;
    const tick = (now) => {
      const t = Math.min((now - start) / dur, 1);
      // easeInOutCubic
      const e = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
      setDisplay(from + (to - from) * e);
      if (t < 1) frame = requestAnimationFrame(tick);
      else fromRef.current = to;
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [raw]);
  return <>{formatKpi(display, fmt)}</>;
}

function formatKpi(v, fmt) {
  if (fmt === "int") return fmtInt(Math.round(v));
  if (fmt === "percent") return `${v.toFixed(1)}%`;
  return fmtCurrency(v);
}

// Helpers -------------------------------------------------------------------
function csvCell(v) {
  const s = v == null ? "" : String(v);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}
function esc(v) {
  return String(v == null ? "" : v)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}
function downloadBlob(content, mime, filename) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
