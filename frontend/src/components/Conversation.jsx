import { useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import AgentTimeline from "./AgentTimeline.jsx";
import Chart from "./Chart.jsx";
import MarkdownText from "./MarkdownText.jsx";
import CodeBlock from "./CodeBlock.jsx";

// The conversation is deliberately not bubble heavy. User turns are compact and
// right of a subtle marker; the assistant answer is large and readable, with the
// live agent timeline rendered inline above the streaming answer.
export default function Conversation({ messages, live }) {
  const endRef = useRef(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, live]);

  return (
    <div className="space-y-8">
      {messages.map((m) => (
        <MessageBlock
          key={m.id}
          role={m.role}
          content={m.content}
          chart={m.chart}
          analysisCode={m.analysis_code}
          analysisOutput={m.analysis_output}
        />
      ))}

      {live && (
        <div className="space-y-4">
          {live.steps.length > 0 && (
            <AgentTimeline steps={live.steps} code={live.code} calc={live.calc} />
          )}
          {live.answering && (
            <MessageBlock
              role="assistant"
              content={live.answer}
              chart={live.chart}
              streaming
            />
          )}
          {live.error && (
            <div className="rounded-[12px] border border-error/20 bg-error/5 px-4 py-3 text-[14px] text-error">
              {live.error}
            </div>
          )}
          {!live.answering && live.steps.length > 0 && (
            <div className="flex items-center gap-1 pl-1 text-[14px] text-secondary">
              Analyzing financial statements
              <span className="dot">.</span>
              <span className="dot">.</span>
              <span className="dot">.</span>
            </div>
          )}
        </div>
      )}
      <div ref={endRef} />
    </div>
  );
}

function MessageBlock({ role, content, chart, streaming, analysisCode, analysisOutput }) {
  if (role === "user") {
    return (
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25, ease: "easeOut" }}
        className="flex justify-end"
      >
        <div className="max-w-[80%] rounded-[16px] rounded-tr-[4px] bg-soft px-4 py-2.5 text-[15px] text-ink">
          {content}
        </div>
      </motion.div>
    );
  }
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: "easeOut" }}
      className="flex gap-3"
    >
      <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-ink text-[11px] font-600 text-white" style={{ fontWeight: 600 }}>
        FC
      </div>
      <div className="prose-fc min-w-0 flex-1 text-[16px] leading-relaxed text-ink">
        <div className="fc-answer">
          <MarkdownText text={content} />
          {streaming && (
            <span className="ml-0.5 inline-block h-4 w-[2px] animate-pulse bg-accent align-middle" />
          )}
        </div>
        {(analysisCode || analysisOutput) && (
          <CodeBlock code={analysisCode} output={analysisOutput} />
        )}
        {chart && <Chart chart={chart} />}
      </div>
    </motion.div>
  );
}
