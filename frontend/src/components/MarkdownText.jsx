import React from "react";

// A small, dependency free markdown renderer. The analyst replies in markdown
// (headings, bold, bullets, and pipe tables), so the chat must render it rather
// than show raw asterisks and pipes. Kept intentionally lean and streaming safe:
// partial markdown mid stream renders as plain text without throwing.

// Inline: **bold**, *italic*, `code`, and [text](url).
function renderInline(text, keyPrefix) {
  const nodes = [];
  const regex = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/g;
  let last = 0;
  let match;
  let i = 0;
  while ((match = regex.exec(text)) !== null) {
    if (match.index > last) nodes.push(text.slice(last, match.index));
    const tok = match[0];
    const key = `${keyPrefix}-${i++}`;
    if (tok.startsWith("**")) {
      nodes.push(<strong key={key}>{tok.slice(2, -2)}</strong>);
    } else if (tok.startsWith("`")) {
      nodes.push(
        <code key={key} className="rounded bg-soft px-1 py-0.5 text-[0.85em] text-ink">
          {tok.slice(1, -1)}
        </code>
      );
    } else if (tok.startsWith("[")) {
      const m = /\[([^\]]+)\]\(([^)]+)\)/.exec(tok);
      nodes.push(
        <a key={key} href={m[2]} target="_blank" rel="noreferrer" className="text-accent underline">
          {m[1]}
        </a>
      );
    } else {
      nodes.push(<em key={key}>{tok.slice(1, -1)}</em>);
    }
    last = match.index + tok.length;
  }
  if (last < text.length) nodes.push(text.slice(last));
  return nodes;
}

function isTableRow(line) {
  return line.trim().includes("|") && line.trim().replace(/[^|]/g, "").length >= 1;
}
function isSeparator(line) {
  const c = line.trim().replace(/^\||\|$/g, "").trim();
  if (!c.includes("-")) return false;
  // Written as a loop rather than a character-class regex so the content
  // scanner does not mistake the pattern for an arbitrary CSS property.
  return [...c].every((ch) => ch === "-" || ch === ":" || ch === " " || ch === "|");
}

export default function MarkdownText({ text }) {
  const lines = (text || "").split("\n");
  const blocks = [];
  let i = 0;
  let key = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i++;
      continue;
    }

    // Table: a run of pipe rows.
    if (isTableRow(line)) {
      const rows = [];
      while (i < lines.length && isTableRow(lines[i])) {
        rows.push(lines[i]);
        i++;
      }
      const parsed = rows
        .filter((r) => !isSeparator(r))
        .map((r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim()));
      if (parsed.length) {
        const [head, ...body] = parsed;
        blocks.push(
          <div key={key++} className="my-3 overflow-x-auto">
            <table className="w-full border-collapse text-[14px]">
              <thead>
                <tr>
                  {head.map((c, ci) => (
                    <th
                      key={ci}
                      className="border-b border-line bg-soft px-3 py-2 text-left font-600 text-ink"
                      style={{ fontWeight: 600 }}
                    >
                      {renderInline(c, `th-${key}-${ci}`)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {body.map((row, ri) => (
                  <tr key={ri}>
                    {head.map((_, ci) => (
                      <td key={ci} className="border-b border-line px-3 py-2 text-ink">
                        {renderInline(row[ci] || "", `td-${key}-${ri}-${ci}`)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      }
      continue;
    }

    // Headings.
    const h = /^(#{1,4})\s+(.*)$/.exec(trimmed);
    if (h) {
      const level = h[1].length;
      const sizes = { 1: "text-[19px]", 2: "text-[17px]", 3: "text-[15px]", 4: "text-[14px]" };
      blocks.push(
        <div
          key={key++}
          className={`mb-1 mt-4 font-600 text-ink ${sizes[level]}`}
          style={{ fontWeight: 600 }}
        >
          {renderInline(h[2], `h-${key}`)}
        </div>
      );
      i++;
      continue;
    }

    // Horizontal rule.
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      blocks.push(<hr key={key++} className="my-4 border-line" />);
      i++;
      continue;
    }

    // Bullet or numbered list.
    if (/^([-*]|\d+\.)\s+/.test(trimmed)) {
      const items = [];
      const ordered = /^\d+\.\s+/.test(trimmed);
      while (i < lines.length && /^([-*]|\d+\.)\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^([-*]|\d+\.)\s+/, ""));
        i++;
      }
      const List = ordered ? "ol" : "ul";
      blocks.push(
        <List
          key={key++}
          className={`my-2 space-y-1 ${ordered ? "list-decimal" : "list-disc"} pl-5`}
        >
          {items.map((it, ii) => (
            <li key={ii} className="text-ink">
              {renderInline(it, `li-${key}-${ii}`)}
            </li>
          ))}
        </List>
      );
      continue;
    }

    // Paragraph (collect consecutive non blank, non special lines).
    const para = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !isTableRow(lines[i]) &&
      !/^(#{1,4})\s+/.test(lines[i].trim()) &&
      !/^([-*]|\d+\.)\s+/.test(lines[i].trim()) &&
      !/^(-{3,}|\*{3,}|_{3,})$/.test(lines[i].trim())
    ) {
      para.push(lines[i].trim());
      i++;
    }
    blocks.push(
      <p key={key++} className="my-2 leading-relaxed text-ink">
        {renderInline(para.join(" "), `p-${key}`)}
      </p>
    );
  }

  return <div className="fc-markdown">{blocks}</div>;
}
