"""
orchestrator/runner.py — Spawns agent subprocesses and captures their output.

The Runner is responsible for invoking the actual AI tools:
  - Writer and Reviewer roles → `claude --print` (Claude Code CLI)
  - Tester role               → `codex` (OpenAI Codex CLI)

Why subprocesses?
  Subprocesses let each agent run in its own isolated environment. The
  orchestrator stays lightweight — it just reads stdout. This also makes it
  easy to swap in different CLI tools without changing the planner logic.

Output files written by this module:
  workspace/output/todo.py          ← writer output
  workspace/output/review_verdict.txt ← reviewer output (APPROVED / REJECTED + notes)
  workspace/output/rejection_notes.txt ← extracted when reviewer rejects
  workspace/output/test_todo.sh     ← tester output
"""

import json
import subprocess
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from config import (
    CLAUDE_CMD,
    CODEX_CMD,
    PROJECT_ROOT,
    OUTPUT_DIR,
    SUBPROCESS_TIMEOUT,
)
from agents.writer import build_writer_prompt
from agents.reviewer import build_reviewer_prompt
from agents.tester import build_tester_prompt


class Runner:
    """Invokes agent CLI tools as subprocesses and saves their output."""

    def __init__(self):
        # Ensure the output directory exists before anything tries to write there.
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def run(self, action: str, context_notes: str = "") -> str:
        """
        Dispatch to the appropriate agent based on the planner's action.

        Args:
            action: One of 'run_writer', 'run_reviewer', 'run_tester'.
            context_notes: Extra notes from the planner passed to the agent.

        Returns:
            The captured stdout from the subprocess (or an error message).
        """
        if action == "run_writer":
            return self._run_writer(context_notes)
        elif action == "run_reviewer":
            return self._run_reviewer(context_notes)
        elif action == "run_tester":
            return self._run_tester(context_notes)
        else:
            raise ValueError(f"Unknown action: {action!r}")

    # ------------------------------------------------------------------
    # Private per-role runners
    # ------------------------------------------------------------------

    def _run_writer(self, context_notes: str) -> str:
        """
        Invoke the writer agent via `claude --print`.

        The writer's full prompt (system + user context) is passed via stdin.
        Output is expected to be raw Python source code, which we save to
        workspace/output/todo.py.
        """
        prompt = build_writer_prompt(context_notes)
        print("[Runner] Running writer agent via claude --print ...")
        output = self._invoke_claude(prompt)

        # Save the code so the reviewer and tester can read it.
        self._save_output(OUTPUT_DIR / "todo.py", output)
        print(f"[Runner] Writer output saved to {OUTPUT_DIR / 'todo.py'}")
        return output

    def _run_reviewer(self, context_notes: str) -> str:
        """
        Invoke the reviewer agent via `claude --print`.

        The reviewer reads todo.py and returns either:
          APPROVED
        or:
          REJECTED
          - issue 1
          - issue 2
          ...

        We parse the verdict and also write rejection_notes.txt if needed, so
        the writer can read them on the next iteration.
        """
        prompt = build_reviewer_prompt(context_notes)
        print("[Runner] Running reviewer agent via claude --print ...")
        output = self._invoke_claude(prompt)

        # Save the full verdict for the tester and planner to read.
        self._save_output(OUTPUT_DIR / "review_verdict.txt", output)
        print(f"[Runner] Review verdict saved to {OUTPUT_DIR / 'review_verdict.txt'}")

        # The reviewer returns a JSON verdict: {"verdict": "approve"|"reject", "issues": [...]}
        # Parse it to decide whether to write rejection notes for the next writer pass.
        # Fall back to plain-text REJECTED check so old-format responses still work.
        is_rejected = False
        rejection_detail = ""
        raw = output.strip()
        # Strip markdown fences if present (same defensive pattern as the planner).
        if raw.startswith("```"):
            lines_r = raw.splitlines()
            raw = "\n".join(l for l in lines_r[1:] if l.strip() != "```").strip()
        try:
            verdict_obj = json.loads(raw)
            if verdict_obj.get("verdict", "").lower() == "reject":
                is_rejected = True
                issues = verdict_obj.get("issues", [])
                rejection_detail = "\n".join(f"- {i}" for i in issues)
        except json.JSONDecodeError:
            # Plain-text fallback: old APPROVED/REJECTED format.
            if raw.upper().startswith("REJECTED"):
                is_rejected = True
                lines_r = raw.splitlines()
                rejection_detail = "\n".join(lines_r[1:]).strip()

        if is_rejected:
            self._save_output(OUTPUT_DIR / "rejection_notes.txt", rejection_detail)
            print("[Runner] Rejection notes extracted and saved.")
        else:
            # Clear any stale rejection notes so the writer isn't confused.
            notes_path = OUTPUT_DIR / "rejection_notes.txt"
            if notes_path.exists():
                notes_path.unlink()

        return output

    def _run_tester(self, context_notes: str) -> str:
        """
        Invoke the tester agent via `codex exec`.

        The tester produces a bash test script (test_todo.sh) that exercises
        all four CLI commands of the todo app.
        """
        prompt = build_tester_prompt(context_notes)
        print("[Runner] Running tester agent via codex exec ...")
        output = self._invoke_codex(prompt)

        self._save_output(OUTPUT_DIR / "test_todo.sh", output)
        print(f"[Runner] Test script saved to {OUTPUT_DIR / 'test_todo.sh'}")
        return output

    # ------------------------------------------------------------------
    # Subprocess helpers
    # ------------------------------------------------------------------

    def _invoke_claude(self, prompt: str) -> str:
        """
        Run `claude --print` with the given prompt piped via stdin.

        `--print` tells Claude Code to run non-interactively: it reads the
        prompt, generates a response, prints it to stdout, and exits.

        Returns the captured stdout as a string, or an error message if the
        subprocess fails or times out.
        """
        return self._run_subprocess(
            cmd=[CLAUDE_CMD, "--print", "--dangerously-skip-permissions"],
            stdin_data=prompt,
            label="claude",
        )

    def _invoke_codex(self, prompt: str) -> str:
        """
        Run `codex exec` with the given prompt passed as a CLI argument.

        `codex exec` supports a non-interactive prompt argument, which avoids
        the TTY requirement of the interactive `codex` command. We ask Codex
        to write its final message to a temp file so progress logs do not get
        mixed into the generated bash script.
        """
        # Save the raw prompt to a timestamped log file for debugging.
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_path = OUTPUT_DIR / f"codex_prompt_{ts}.txt"
        self._save_output(log_path, prompt)

        with NamedTemporaryFile(
            mode="w+",
            encoding="utf-8",
            suffix=".txt",
            dir=OUTPUT_DIR,
            delete=False,
        ) as output_file:
            output_path = Path(output_file.name)

        try:
            result = subprocess.run(
                [
                    CODEX_CMD,
                    "exec",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "workspace-write",
                    "--color",
                    "never",
                    "--output-last-message",
                    str(output_path),
                    prompt,
                ],
                capture_output=True,
                text=True,
                timeout=SUBPROCESS_TIMEOUT,
                cwd=PROJECT_ROOT,
            )

            if result.returncode != 0:
                error_msg = (
                    f"[codex] Subprocess exited with code {result.returncode}.\n"
                    f"STDERR:\n{result.stderr.strip()}"
                )
                print(error_msg)
                return error_msg

            if not output_path.exists():
                msg = "[codex] Exec completed but did not write a final response file."
                print(msg)
                return msg

            return output_path.read_text(encoding="utf-8")

        except subprocess.TimeoutExpired:
            msg = f"[codex] Subprocess timed out after {SUBPROCESS_TIMEOUT}s."
            print(msg)
            return msg

        except FileNotFoundError:
            msg = (
                f"[codex] Command not found: {CODEX_CMD!r}. "
                "Is the CLI tool installed and on your PATH?"
            )
            print(msg)
            return msg

        finally:
            output_path.unlink(missing_ok=True)

    def _run_subprocess(self, cmd: list, stdin_data: str, label: str) -> str:
        """
        Core subprocess helper: runs a command, captures output, handles errors.

        Args:
            cmd: The command + arguments list (e.g. ['claude', '--print']).
            stdin_data: Text to pipe into the process via stdin.
            label: Human-readable name for log messages.

        Returns:
            stdout from the process, or a formatted error string.
        """
        # Also save the raw prompt to a timestamped log file for debugging.
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_path = OUTPUT_DIR / f"{label}_prompt_{ts}.txt"
        self._save_output(log_path, stdin_data)

        try:
            result = subprocess.run(
                cmd,
                input=stdin_data,          # pipe prompt into stdin
                capture_output=True,        # collect stdout and stderr
                text=True,                  # decode bytes → str automatically
                timeout=SUBPROCESS_TIMEOUT, # kill after N seconds
            )

            if result.returncode != 0:
                # Non-zero exit: log stderr and return a descriptive error.
                error_msg = (
                    f"[{label}] Subprocess exited with code {result.returncode}.\n"
                    f"STDERR:\n{result.stderr.strip()}"
                )
                print(error_msg)
                return error_msg

            return result.stdout

        except subprocess.TimeoutExpired:
            msg = f"[{label}] Subprocess timed out after {SUBPROCESS_TIMEOUT}s."
            print(msg)
            return msg

        except FileNotFoundError:
            msg = (
                f"[{label}] Command not found: {cmd[0]!r}. "
                "Is the CLI tool installed and on your PATH?"
            )
            print(msg)
            return msg

    # ------------------------------------------------------------------
    # File I/O helper
    # ------------------------------------------------------------------

    @staticmethod
    def _save_output(path: Path, content: str) -> None:
        """Write content to path, creating parent directories as needed."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
