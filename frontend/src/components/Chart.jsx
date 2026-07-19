import { useMemo, useState } from "react";
import { motion } from "framer-motion";

// Inline chart for the analyst's verified numbers. Drawn as plain SVG in the
// brand palette rather than pulled from a chart library: the design system asks
// for one restrained accent and calm geometry, and a dependency would give us
// neither for free. Bars animate up once, then hold still.

const W = 700;
const H = 260;
const PAD = { top: 24, right: 16, bottom: 46, left: 56 };

function niceTicks(min, max, count = 4) {
  const span = max - min || 1;
  const rawStep = span / count;
  const mag = Math.pow(10, Math.floor(Math.log10(rawStep)));
  const norm = rawStep / mag;
  const step = (norm >= 5 ? 10 : norm >= 2 ? 5 : norm >= 1 ? 2 : 1) * mag;
  const start = Math.floor(min / step) * step;
  const end = Math.ceil(max / step) * step;
  const ticks = [];
  for (let v = start; v <= end + step / 2; v += step) ticks.push(v);
  return ticks;
}

function fmt(value) {
  if (value === 0) return "0";
  const a = Math.abs(value);
  if (a >= 1e9) return `${(value / 1e9).toFixed(1)}B`;
  if (a >= 1e6) return `${(value / 1e6).toFixed(1)}M`;
  if (a >= 1e3) return `${(value / 1e3).toFixed(0)}K`;
  if (a >= 1) return `${Math.round(value)}`;
  return value.toFixed(2);
}

function fmtFull(value) {
  return value.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

export default function Chart({ chart }) {
  const [hover, setHover] = useState(null);

  const model = useMemo(() => {
    const series = (chart?.series || []).filter(
      (p) => p && Number.isFinite(Number(p.value))
    );
    if (series.length < 2) return null;

    const values = series.map((p) => Number(p.value));
    const rawMin = Math.min(...values);
    const rawMax = Math.max(...values);
    const ticks = niceTicks(Math.min(0, rawMin), rawMax);
    const min = Math.min(...ticks);
    const max = Math.max(...ticks);

    const plotW = W - PAD.left - PAD.right;
    const plotH = H - PAD.top - PAD.bottom;
    const scaleY = (v) => PAD.top + plotH - ((v - min) / (max - min || 1)) * plotH;
    const band = plotW / series.length;
    const barW = Math.min(band * 0.62, 56);

    return {
      series,
      ticks,
      zeroY: scaleY(0),
      bars: series.map((p, i) => {
        const v = Number(p.value);
        const y = scaleY(v);
        const base = scaleY(0);
        return {
          label: String(p.label),
          value: v,
          x: PAD.left + band * i + (band - barW) / 2,
          y: Math.min(y, base),
          h: Math.max(Math.abs(base - y), 1.5),
          w: barW,
          cx: PAD.left + band * i + band / 2,
        };
      }),
      scaleY,
    };
  }, [chart]);

  if (!model) return null;

  const rotate = model.bars.some((b) => b.label.length > 7);

  return (
    <figure className="my-2 rounded-[12px] border border-line bg-canvas p-4">
      <figcaption className="mb-1 flex items-baseline justify-between gap-3">
        <span className="text-[14px] text-ink" style={{ fontWeight: 500 }}>
          {chart.title || "Analysis"}
        </span>
        {chart.y_label && (
          <span className="text-[11px] uppercase tracking-wider text-muted">
            {chart.y_label}
          </span>
        )}
      </figcaption>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full"
        style={{ height: "auto" }}
        role="img"
        aria-label={`${chart.title || "Chart"}: ${model.series
          .map((p) => `${p.label} ${p.value}`)
          .join(", ")}`}
      >
        {/* Gridlines and value axis */}
        {model.ticks.map((t) => {
          const y = model.scaleY(t);
          return (
            <g key={t}>
              <line
                x1={PAD.left}
                x2={W - PAD.right}
                y1={y}
                y2={y}
                stroke="#E5E5E5"
                strokeWidth="1"
              />
              <text
                x={PAD.left - 10}
                y={y}
                textAnchor="end"
                dominantBaseline="middle"
                fill="#8A8A8A"
                fontSize="11"
              >
                {fmt(t)}
              </text>
            </g>
          );
        })}

        {/* Baseline */}
        <line
          x1={PAD.left}
          x2={W - PAD.right}
          y1={model.zeroY}
          y2={model.zeroY}
          stroke="#DADADA"
          strokeWidth="1"
        />

        {model.bars.map((b, i) => (
          <g
            key={`${b.label}-${i}`}
            onMouseEnter={() => setHover(i)}
            onMouseLeave={() => setHover(null)}
          >
            {/* Generous invisible hover target keeps the interaction calm */}
            <rect
              x={b.cx - (W - PAD.left - PAD.right) / model.bars.length / 2}
              y={PAD.top}
              width={(W - PAD.left - PAD.right) / model.bars.length}
              height={H - PAD.top - PAD.bottom}
              fill="transparent"
            />
            <motion.rect
              initial={{ height: 0, y: model.zeroY }}
              animate={{ height: b.h, y: b.y }}
              transition={{
                duration: 0.5,
                delay: i * 0.04,
                ease: [0.16, 1, 0.3, 1],
              }}
              x={b.x}
              width={b.w}
              rx="3"
              fill="#10A37F"
              fillOpacity={hover === null || hover === i ? 1 : 0.35}
              style={{ transition: "fill-opacity 150ms ease" }}
            />
            {hover === i && (
              <text
                x={b.cx}
                y={b.y - 8}
                textAnchor="middle"
                fill="#0D0D0D"
                fontSize="12"
                fontWeight="600"
              >
                {fmtFull(b.value)}
              </text>
            )}
            <text
              x={rotate ? b.cx : b.cx}
              y={H - PAD.bottom + 16}
              textAnchor={rotate ? "end" : "middle"}
              fill={hover === i ? "#0D0D0D" : "#8A8A8A"}
              fontSize="11"
              transform={rotate ? `rotate(-35 ${b.cx} ${H - PAD.bottom + 16})` : undefined}
            >
              {b.label}
            </text>
          </g>
        ))}
      </svg>

      {chart.x_label && (
        <div className="mt-1 text-center text-[11px] text-muted">{chart.x_label}</div>
      )}
    </figure>
  );
}
