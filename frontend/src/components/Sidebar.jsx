import { motion } from "framer-motion";
import { Plus, FileText, LogOut, PanelLeftClose } from "lucide-react";
import Logo from "./Logo.jsx";
import { useAuth } from "../context/AuthContext.jsx";

export default function Sidebar({
  projects,
  activeId,
  onSelect,
  onNew,
  onCollapse,
}) {
  const { user, logout } = useAuth();
  return (
    <aside className="flex h-full w-[260px] flex-col border-r border-line bg-soft">
      <div className="flex items-center justify-between px-4 py-4">
        <Logo variant="dark" />
        <button
          onClick={onCollapse}
          className="rounded-[6px] p-1.5 text-muted hover:bg-line/60 hover:text-ink"
          title="Collapse"
        >
          <PanelLeftClose className="h-4 w-4" />
        </button>
      </div>

      <div className="px-3">
        <button
          onClick={onNew}
          className="flex h-10 w-full items-center gap-2 rounded-[8px] border border-line bg-canvas px-3 text-[14px] font-500 text-ink shadow-s transition-colors hover:bg-white"
          style={{ fontWeight: 500 }}
        >
          <Plus className="h-4 w-4" /> New analysis
        </button>
      </div>

      <div className="mt-6 px-4 text-[12px] uppercase tracking-wider text-muted">
        Projects
      </div>
      <nav className="mt-2 flex-1 overflow-y-auto px-2">
        {projects.length === 0 && (
          <p className="px-2 py-3 text-[13px] text-muted">No analyses yet.</p>
        )}
        {projects.map((p) => (
          <motion.button
            key={p.id}
            onClick={() => onSelect(p.id)}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2 }}
            className={`mb-0.5 flex w-full items-center gap-2 rounded-[8px] px-2.5 py-2 text-left text-[14px] transition-colors ${
              activeId === p.id
                ? "bg-canvas text-ink shadow-s"
                : "text-secondary hover:bg-line/40 hover:text-ink"
            }`}
          >
            <FileText className="h-4 w-4 shrink-0 opacity-60" />
            <span className="truncate">{p.title}</span>
          </motion.button>
        ))}
      </nav>

      <div className="border-t border-line p-3">
        <div className="flex items-center justify-between">
          <div className="min-w-0">
            <div className="truncate text-[13px] text-ink">{user?.email}</div>
            <div className="text-[11px] text-muted">Session active</div>
          </div>
          <button
            onClick={logout}
            className="rounded-[6px] p-2 text-muted hover:bg-line/60 hover:text-ink"
            title="Sign out"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </aside>
  );
}
