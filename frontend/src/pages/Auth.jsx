import { useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ArrowRight, Loader2, Mail } from "lucide-react";
import { api } from "../lib/api.js";
import { useAuth } from "../context/AuthContext.jsx";
import Logo from "../components/Logo.jsx";
import Button from "../components/ui/Button.jsx";
import Input from "../components/ui/Input.jsx";

export default function Auth() {
  const { login } = useAuth();
  const [step, setStep] = useState("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const codeRef = useRef(null);

  async function sendCode(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api.requestCode(email);
      setStep("code");
      setTimeout(() => codeRef.current?.focus(), 350);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function verify(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res = await api.verify(email, code);
      login(res.token, res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen">
      {/* Left rail, quietly powerful brand statement */}
      <div className="hidden w-1/2 flex-col justify-between bg-ink p-14 lg:flex">
        <Logo variant="light" />
        <div>
          <h1 className="text-white" style={{ fontSize: 48, lineHeight: 1.1, fontWeight: 600 }}>
            Your autonomous
            <br />
            financial analyst.
          </h1>
          <p className="mt-6 max-w-md text-[17px] leading-relaxed text-white/60">
            Upload documents, ask in plain language, and watch a senior analyst
            read, calculate, and produce board ready reports alongside you.
          </p>
        </div>
        <div className="flex gap-8 text-[13px] text-white/40">
          <span>Reads PDF, XLSX, CSV, PPTX</span>
          <span>Live voice analyst</span>
          <span>Exports PDF and Word</span>
        </div>
      </div>

      {/* Right, the auth card */}
      <div className="flex w-full items-center justify-center bg-canvas p-6 lg:w-1/2">
        <div className="w-full max-w-[380px]">
          <div className="mb-10 lg:hidden">
            <Logo variant="dark" />
          </div>

          <AnimatePresence mode="wait">
            {step === "email" ? (
              <motion.form
                key="email"
                onSubmit={sendCode}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.25, ease: "easeOut" }}
              >
                <h2 style={{ fontSize: 32, lineHeight: 1.2, fontWeight: 600 }}>Sign in</h2>
                <p className="mt-2 text-[15px] text-secondary">
                  Enter your email and we will send a verification code.
                </p>
                <div className="mt-8">
                  <label className="mb-2 block text-[13px] text-muted">Email address</label>
                  <Input
                    type="email"
                    required
                    autoFocus
                    placeholder="you@company.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>
                {error && <p className="mt-3 text-[13px] text-error">{error}</p>}
                <Button type="submit" disabled={busy} className="mt-6 w-full">
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mail className="h-4 w-4" />}
                  Send code
                </Button>
              </motion.form>
            ) : (
              <motion.form
                key="code"
                onSubmit={verify}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.25, ease: "easeOut" }}
              >
                <h2 style={{ fontSize: 32, lineHeight: 1.2, fontWeight: 600 }}>Check your email</h2>
                <p className="mt-2 text-[15px] text-secondary">
                  We sent a 6 digit code to <span className="text-ink">{email}</span>.
                </p>
                <div className="mt-8">
                  <label className="mb-2 block text-[13px] text-muted">Verification code</label>
                  <Input
                    ref={codeRef}
                    inputMode="numeric"
                    maxLength={6}
                    required
                    placeholder="000000"
                    value={code}
                    onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                    className="text-center text-[22px] tracking-[0.4em]"
                  />
                </div>
                {error && <p className="mt-3 text-[13px] text-error">{error}</p>}
                <Button type="submit" disabled={busy || code.length < 6} className="mt-6 w-full">
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
                  Verify and continue
                </Button>
                <button
                  type="button"
                  onClick={() => { setStep("email"); setCode(""); setError(""); }}
                  className="mt-4 w-full text-center text-[13px] text-muted hover:text-ink"
                >
                  Use a different email
                </button>
              </motion.form>
            )}
          </AnimatePresence>

          <p className="mt-10 text-[12px] leading-relaxed text-muted">
            Your session stays active for 30 days. Your account and projects
            persist. In development the code prints to the API console.
          </p>
        </div>
      </div>
    </div>
  );
}
