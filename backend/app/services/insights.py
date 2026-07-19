"""Turn a tabular document into a complete analytical digest and dashboard feed.

Two consumers, one computation:

  digest_text(insights)   a compact, COMPLETE text summary (every month, every
                          region, computed over all rows) that is injected into
                          the model context. This is what stops the analyst from
                          only seeing the first page of rows: even when the raw
                          context is truncated for the prompt budget, the rolled
                          up totals for the entire dataset are always present.

  compute_insights(path)  a structured dict that powers the live Insights
                          dashboard on the frontend: KPIs, dimensions to filter
                          on, a date field, and a capped set of records so the
                          browser can recompute every chart reactively as the
                          user toggles filters, like a mini business dashboard.

Everything is generic. We do not assume Nexova specific column names; we detect
the value column (revenue like), the date column, and the categorical
dimensions from the data itself, so any financial CSV or spreadsheet works.

No em dash is used anywhere in output text.
"""
from __future__ import annotations

import logging
import os
import warnings

# Mixed and ISO date strings are parsed row by row on purpose; the fallback is
# expected and does not need to warn on every upload.
warnings.filterwarnings("ignore", message="Could not infer format")

logger = logging.getLogger("finance_copilot.insights")

# Column name hints, matched case insensitively as substrings.
VALUE_HINTS = [
    "revenue", "sales", "amount", "total", "net", "gross_profit", "gross profit",
    "value", "price", "income", "spend", "cost",
]
PROFIT_HINTS = ["gross_profit", "gross profit", "profit", "margin_usd"]
MARGIN_HINTS = ["margin_pct", "margin %", "gross_margin", "margin"]
COUNT_CAP = 5000           # rows shipped to the interactive dashboard
MAX_DIM_CARDINALITY = 40   # a column with more distinct values is not a filter
MAX_TOP_RECORDS = 10


def compute_insights(path: str, kind: str) -> dict | None:
    """Return a dashboard ready structure, or None if the file is not tabular."""
    if kind not in ("csv", "xlsx"):
        return None
    try:
        import pandas as pd

        if kind == "csv":
            df = pd.read_csv(path)
        else:
            df = pd.read_excel(path)
    except Exception as exc:  # noqa: BLE001
        logger.warning("insights: could not read %s: %s", path, exc)
        return None

    if df is None or df.empty:
        return None

    df = df.dropna(axis=1, how="all")
    df.columns = [str(c).strip() for c in df.columns]

    numeric_cols = [c for c in df.columns if _is_numeric(df[c])]
    date_field = _detect_date_field(df)
    value_field = _detect_value_field(df, numeric_cols)
    profit_field = _match(df.columns, PROFIT_HINTS, numeric_cols)
    margin_field = _match(df.columns, MARGIN_HINTS, df.columns)

    dimensions = _detect_dimensions(df, date_field)

    kpis = _kpis(df, value_field, profit_field, margin_field)
    breakdowns = _breakdowns(df, dimensions, value_field)
    timeseries = _timeseries(df, date_field, value_field)
    top_records = _top_records(df, value_field, dimensions, date_field)
    records = _records(df, dimensions, date_field, value_field, profit_field)

    return {
        "available": True,
        "kind": "tabular",
        "row_count": int(len(df)),
        "columns": list(df.columns),
        "numeric_columns": numeric_cols,
        "date_field": date_field,
        "value_field": value_field,
        "value_label": _label(value_field) if value_field else "Value",
        "profit_field": profit_field,
        "margin_field": margin_field,
        "kpis": kpis,
        "dimensions": dimensions,
        "breakdowns": breakdowns,
        "timeseries": timeseries,
        "top_records": top_records,
        "records": records,
        "record_fields": _record_fields(dimensions, date_field, value_field, profit_field),
        "capped": len(df) > COUNT_CAP,
    }


# Detection helpers ----------------------------------------------------------
def _is_numeric(series) -> bool:
    import pandas as pd

    if pd.api.types.is_numeric_dtype(series):
        return True
    # Try to coerce object columns that are really numbers.
    coerced = pd.to_numeric(
        series.astype(str).str.replace(r"[,$%()]", "", regex=True), errors="coerce"
    )
    return coerced.notna().mean() > 0.8


def _to_num(series):
    import pandas as pd

    if pd.api.types.is_numeric_dtype(series):
        return series
    return pd.to_numeric(
        series.astype(str).str.replace(r"[,$%()]", "", regex=True), errors="coerce"
    )


def _detect_date_field(df) -> str | None:
    import pandas as pd

    best = None
    best_hits = 0.0
    for c in df.columns:
        name = c.lower()
        if not any(k in name for k in ("date", "period", "month", "day", "close")):
            continue
        parsed = pd.to_datetime(df[c], errors="coerce")
        hits = parsed.notna().mean()
        if hits > 0.6 and hits > best_hits:
            best, best_hits = c, hits
    return best


def _detect_value_field(df, numeric_cols) -> str | None:
    if not numeric_cols:
        return None
    # Prefer a hinted name, else the numeric column with the largest total.
    for hint in VALUE_HINTS:
        for c in numeric_cols:
            if hint in c.lower():
                return c
    sums = {c: float(_to_num(df[c]).abs().sum()) for c in numeric_cols}
    return max(sums, key=sums.get) if sums else None


def _match(columns, hints, allowed=None):
    allowed = list(allowed) if allowed is not None else list(columns)
    for hint in hints:
        for c in columns:
            if c in allowed and hint in c.lower():
                return c
    return None


def _detect_dimensions(df, date_field) -> dict:
    import pandas as pd

    dims: dict = {}
    for c in df.columns:
        if c == date_field:
            continue
        series = df[c]
        # Measures (numbers) are not filters. Only genuine categories qualify.
        if pd.api.types.is_numeric_dtype(series):
            continue
        nun = series.nunique(dropna=True)
        if 1 < nun <= MAX_DIM_CARDINALITY:
            values = [str(v) for v in series.dropna().unique().tolist()]
            values = sorted(values)[:MAX_DIM_CARDINALITY]
            dims[c] = {"values": values, "count": int(nun)}
    # If a date field exists, expose a Month dimension derived from it.
    if date_field:
        months = pd.to_datetime(df[date_field], errors="coerce").dt.strftime("%Y-%m")
        uniq = sorted(m for m in months.dropna().unique().tolist())
        if 1 < len(uniq) <= MAX_DIM_CARDINALITY and "Month" not in dims:
            dims["Month"] = {"values": uniq, "count": len(uniq), "derived_from": date_field}
    return dims


# Aggregation helpers --------------------------------------------------------
def _kpis(df, value_field, profit_field, margin_field) -> list[dict]:
    kpis: list[dict] = []
    kpis.append({"label": "Records", "value": int(len(df)), "format": "int"})
    if value_field:
        total = float(_to_num(df[value_field]).sum())
        kpis.append({"label": _label(value_field), "value": round(total, 2), "format": "currency"})
        kpis.append({
            "label": f"Avg {_label(value_field)}",
            "value": round(total / max(len(df), 1), 2),
            "format": "currency",
        })
    if profit_field and profit_field != value_field:
        profit = float(_to_num(df[profit_field]).sum())
        kpis.append({"label": _label(profit_field), "value": round(profit, 2), "format": "currency"})
        if value_field:
            rev = float(_to_num(df[value_field]).sum())
            if rev:
                kpis.append({
                    "label": "Gross Margin",
                    "value": round(100 * profit / rev, 1),
                    "format": "percent",
                })
    return kpis


def _breakdowns(df, dimensions, value_field) -> dict:
    import pandas as pd

    out: dict = {}
    if not value_field:
        return out
    vals = _to_num(df[value_field])
    frame = df.copy()
    frame["__v"] = vals
    if any(d.get("derived_from") for d in dimensions.values()):
        date_field = next(d["derived_from"] for d in dimensions.values() if d.get("derived_from"))
        frame["Month"] = pd.to_datetime(df[date_field], errors="coerce").dt.strftime("%Y-%m")
    for dim in dimensions:
        if dim not in frame.columns:
            continue
        grp = frame.groupby(dim)["__v"].agg(["sum", "count"]).reset_index()
        grp = grp.sort_values("sum", ascending=False).head(MAX_DIM_CARDINALITY)
        out[dim] = [
            {"key": str(r[dim]), "value": round(float(r["sum"]), 2), "count": int(r["count"])}
            for _, r in grp.iterrows()
        ]
    return out


def _timeseries(df, date_field, value_field) -> list[dict]:
    import pandas as pd

    if not date_field or not value_field:
        return []
    dates = pd.to_datetime(df[date_field], errors="coerce")
    vals = _to_num(df[value_field])
    frame = pd.DataFrame({"m": dates.dt.strftime("%Y-%m"), "v": vals}).dropna(subset=["m"])
    if frame.empty:
        return []
    grp = frame.groupby("m")["v"].sum().reset_index().sort_values("m")
    return [{"date": r["m"], "value": round(float(r["v"]), 2)} for _, r in grp.iterrows()]


def _top_records(df, value_field, dimensions, date_field) -> list[dict]:
    if not value_field:
        return []
    frame = df.copy()
    frame["__v"] = _to_num(frame[value_field])
    frame = frame.sort_values("__v", ascending=False).head(MAX_TOP_RECORDS)
    id_col = _id_column(df)
    label_dims = [d for d in dimensions if not dimensions[d].get("derived_from")][:3]
    records = []
    for _, r in frame.iterrows():
        rec = {}
        if id_col:
            rec[id_col] = str(r[id_col])
        for d in label_dims:
            rec[d] = str(r[d])
        rec[_label(value_field)] = round(float(r["__v"]), 2)
        records.append(rec)
    return records


def _records(df, dimensions, date_field, value_field, profit_field) -> list[dict]:
    import pandas as pd

    fields = _record_fields(dimensions, date_field, value_field, profit_field)
    frame = df.head(COUNT_CAP)
    out = []
    for _, r in frame.iterrows():
        rec = {}
        for f in fields:
            if f == "Month" and date_field:
                d = pd.to_datetime(r.get(date_field), errors="coerce")
                rec["Month"] = "" if pd.isna(d) else d.strftime("%Y-%m")
                continue
            if f not in df.columns:
                continue
            v = r[f]
            if f in (value_field, profit_field):
                num = pd.to_numeric(
                    str(v).replace(",", "").replace("$", "").replace("%", ""), errors="coerce"
                )
                rec[f] = None if pd.isna(num) else float(num)
            else:
                rec[f] = "" if pd.isna(v) else str(v)
        out.append(rec)
    return out


def _record_fields(dimensions, date_field, value_field, profit_field) -> list[str]:
    fields: list[str] = []
    for d in dimensions:
        if dimensions[d].get("derived_from"):
            continue
        if d not in fields:
            fields.append(d)
    if "Month" in dimensions and "Month" not in fields:
        fields.append("Month")
    for f in (value_field, profit_field):
        if f and f not in fields:
            fields.append(f)
    return fields


def _id_column(df) -> str | None:
    for c in df.columns:
        name = c.lower()
        if name.endswith("_id") or name == "id" or "order" in name and "id" in name:
            return c
    return None


def _label(field: str) -> str:
    if not field:
        return "Value"
    return field.replace("_USD", "").replace("_", " ").replace("Usd", "").strip().title()


# Digest text for the model --------------------------------------------------
def digest_text(insights: dict, filename: str = "") -> str:
    """A compact but COMPLETE textual rollup for the model context."""
    if not insights or not insights.get("available"):
        return ""
    lines: list[str] = []
    lines.append(f"[Complete analytical digest{': ' + filename if filename else ''}]")
    lines.append(f"Rows: {insights['row_count']} | Columns: {len(insights['columns'])}")
    if insights.get("date_field"):
        ts = insights.get("timeseries") or []
        if ts:
            lines.append(
                f"Date field: {insights['date_field']} | Period coverage: "
                f"{ts[0]['date']} to {ts[-1]['date']} ({len(ts)} periods)"
            )
    if insights.get("kpis"):
        kpi_bits = []
        for k in insights["kpis"]:
            kpi_bits.append(f"{k['label']}={_fmt_val(k['value'], k['format'])}")
        lines.append("Totals across ALL rows: " + " | ".join(kpi_bits))
    # Every breakdown, computed over the full dataset, so no month or region is
    # ever missed because of context truncation.
    for dim, rows in (insights.get("breakdowns") or {}).items():
        parts = [f"{r['key']}: {_fmt_val(r['value'], 'currency')} (n={r['count']})" for r in rows]
        lines.append(f"By {dim}: " + "; ".join(parts))
    if insights.get("timeseries"):
        parts = [f"{p['date']}: {_fmt_val(p['value'], 'currency')}" for p in insights["timeseries"]]
        lines.append("Trend by period: " + "; ".join(parts))
    if insights.get("top_records"):
        lines.append("Top records: " + "; ".join(
            ", ".join(f"{k}={v}" for k, v in rec.items()) for rec in insights["top_records"][:5]
        ))
    return "\n".join(lines)


def scoped_digest(path: str, kind: str, scope: str) -> tuple[str, int]:
    """Return (digest_text, matched_rows) for rows matching a scope term.

    Scope is a free text filter such as a country, region, month, or segment.
    Rows are matched case insensitively across every text column and a derived
    Month, so "Germany", "Europe", or "September" all work. This gives exact
    subset figures for a filtered report instead of asking the model to guess.
    """
    if not scope or kind not in ("csv", "xlsx"):
        return "", 0
    try:
        import pandas as pd

        df = pd.read_csv(path) if kind == "csv" else pd.read_excel(path)
    except Exception:  # noqa: BLE001
        return "", 0
    if df is None or df.empty:
        return "", 0

    df.columns = [str(c).strip() for c in df.columns]
    term = scope.strip().lower()
    date_field = _detect_date_field(df)

    mask = pd.Series(False, index=df.index)
    for c in df.columns:
        if not pd.api.types.is_numeric_dtype(df[c]):
            mask = mask | df[c].astype(str).str.lower().str.contains(term, na=False, regex=False)
    if date_field:
        months = pd.to_datetime(df[date_field], errors="coerce").dt.strftime("%B").str.lower()
        mask = mask | months.str.contains(term, na=False, regex=False)

    matched = df[mask]
    if matched.empty:
        return "", 0

    # Reuse the standard digest pipeline on the filtered frame by writing it to a
    # temporary file, so the scoped numbers use the exact same logic as the whole
    # file digest.
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w", newline="") as tmp:
        matched.to_csv(tmp.name, index=False)
        tmp_path = tmp.name
    try:
        ins = compute_insights(tmp_path, "csv")
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    if not ins:
        return "", len(matched)
    text = digest_text(ins, f"filtered to '{scope}'")
    return f"[Scoped analysis: {scope} ({len(matched)} matching rows)]\n{text}", int(len(matched))


def _fmt_val(value, fmt: str) -> str:
    try:
        if fmt == "currency":
            return f"${value:,.0f}"
        if fmt == "percent":
            return f"{value:.1f}%"
        if fmt == "int":
            return f"{int(value):,}"
    except (TypeError, ValueError):
        pass
    return str(value)
