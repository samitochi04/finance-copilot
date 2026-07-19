"""Guarded execution of model generated analysis code.

Generated code runs in a separate Python process with a wall clock timeout, CPU
and memory limits, a scrubbed environment, and a temporary working directory.
This isolates a crash, a runaway loop, or a memory bomb from the API process.

The document text is passed as a JSON file loaded by a small preamble rather
than embedded in the source, so a large or awkwardly quoted document cannot
break the generated program. The model's code then runs at module level, which
is exactly the shape it is asked to produce (a script that reads TEXT).

Note for production: process isolation is a pragmatic boundary, not a true
security sandbox. Untrusted execution at scale belongs in a locked down
container with seccomp, no network namespace, and a read only root filesystem
(for example gVisor or Firecracker microVMs). The limits below are the sensible
floor, not the ceiling.
"""
import json
import logging
import os
import subprocess
import sys
import tempfile

logger = logging.getLogger("finance_copilot.sandbox")

TIMEOUT_SECONDS = 15
MAX_MEMORY_BYTES = 512 * 1024 * 1024
MAX_OUTPUT_CHARS = 4000

PREAMBLE = (
    "import json as _json, sys as _sys\n"
    "with open(_sys.argv[1], 'r', encoding='utf-8') as _f:\n"
    "    TEXT = _json.load(_f)\n"
    "FILES = _sys.argv[2:]\n"  # full source files, for complete row level accuracy
    "del _json, _f\n"
)


def _limits() -> None:
    """Applied in the child process before exec (POSIX only)."""
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
        resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY_BYTES, MAX_MEMORY_BYTES))
        resource.setrlimit(resource.RLIMIT_FSIZE, (5 * 1024 * 1024, 5 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception:  # noqa: BLE001
        pass  # Limits are best effort; the timeout is the hard backstop.


def run_analysis(code: str, text: str, data_files: list[str] | None = None) -> str:
    if not code.strip():
        return "No analysis code was generated."

    with tempfile.TemporaryDirectory() as workdir:
        text_path = os.path.join(workdir, "text.json")
        prog_path = os.path.join(workdir, "analysis.py")
        with open(text_path, "w", encoding="utf-8") as f:
            json.dump(text, f)
        with open(prog_path, "w", encoding="utf-8") as f:
            f.write(PREAMBLE + "\n" + code + "\n")

        # Copy the real source files in so generated code can read every row with
        # the stdlib csv module. This is what lets analysis scale past the text
        # budget to thousands of rows with exact figures.
        copied: list[str] = []
        import shutil

        for i, src in enumerate(data_files or []):
            try:
                ext = os.path.splitext(src)[1].lower() or ".dat"
                dst = os.path.join(workdir, f"input_{i}{ext}")
                shutil.copyfile(src, dst)
                copied.append(dst)
            except Exception:  # noqa: BLE001
                continue

        try:
            result = subprocess.run(
                [sys.executable, "-I", "-S", prog_path, text_path, *copied],
                capture_output=True,
                text=True,
                timeout=TIMEOUT_SECONDS,
                cwd=workdir,
                env={"PATH": "/usr/bin:/bin", "HOME": workdir, "PYTHONIOENCODING": "utf-8"},
                preexec_fn=_limits if os.name == "posix" else None,
            )
        except subprocess.TimeoutExpired:
            return f"Calculation timed out after {TIMEOUT_SECONDS} seconds."
        except Exception as exc:  # noqa: BLE001
            logger.exception("Sandbox failed to launch")
            return f"Calculation could not run: {exc}"

    out = (result.stdout or "").strip()
    if len(out) > MAX_OUTPUT_CHARS:
        out = out[:MAX_OUTPUT_CHARS] + "\n... output truncated ..."

    if result.returncode != 0:
        err = (result.stderr or "").strip()
        last = err.splitlines()[-1] if err else f"exit code {result.returncode}"
        # Surface the failure honestly. The reasoning model is told to treat
        # calculations as ground truth, so a silent empty result would be worse
        # than an explicit note that the computation did not succeed.
        return (out + "\n" if out else "") + f"note: the analysis script failed ({last})"

    return out or "The script ran but printed no output."
