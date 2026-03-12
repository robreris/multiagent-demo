"""
context_builder.py — Assembles prompt context from workspace files.

Each agent role needs a different combination of workspace files as context.
This module reads those files and returns a single formatted string that gets
passed as the user-turn message when invoking a subprocess agent.

Why a separate module?
  Keeping prompt assembly here means the agent modules (writer.py, etc.) only
  need to describe *what* they want; they don't duplicate file-reading logic.
"""

from pathlib import Path
from config import TASKS_DIR, OUTPUT_DIR


def _read_file(path: Path, label: str) -> str:
    """
    Read a file and wrap its content in a labelled markdown block.

    Returns a placeholder string if the file does not exist, so the pipeline
    can continue even when optional files (like rejection notes) are absent.
    """
    if not path.exists():
        return f"### {label}\n_(file not found: {path})_\n"
    content = path.read_text(encoding="utf-8").strip()
    return f"### {label}\n```\n{content}\n```\n"


def build_writer_context() -> str:
    """
    Build context for the writer agent.

    The writer needs:
    - The task specification (what to build and how).
    - Any rejection notes from a previous reviewer pass, so it knows what to fix.
    """
    task_spec = _read_file(TASKS_DIR / "todo_app.md", "Task Specification")

    # Rejection notes are written by the reviewer when it rejects the code.
    # On the first iteration this file won't exist — that's fine.
    rejection_notes = _read_file(OUTPUT_DIR / "rejection_notes.txt", "Reviewer Rejection Notes")

    return (
        "You are being asked to write code for the following task.\n\n"
        + task_spec
        + "\n"
        + rejection_notes
        + "\nWrite the complete implementation in a single Python file.\n"
        "Output ONLY the raw Python source — no markdown fences, no explanation.\n"
        "The file will be saved as workspace/output/todo.py automatically.\n"
    )


def build_reviewer_context() -> str:
    """
    Build context for the reviewer agent.

    The reviewer needs:
    - The task specification (to know the acceptance criteria).
    - The latest code written by the writer agent.
    """
    task_spec = _read_file(TASKS_DIR / "todo_app.md", "Task Specification")
    code = _read_file(OUTPUT_DIR / "todo.py", "Latest Code (todo.py)")

    return (
        "You are a code reviewer. Review the code below against the task specification.\n\n"
        + task_spec
        + "\n"
        + code
        + "\nRespond with one of:\n"
        "  APPROVED — if all acceptance criteria are met.\n"
        "  REJECTED — followed by a bullet list of specific issues to fix.\n\n"
        "Be strict but fair. Only approve code that fully satisfies every criterion.\n"
    )


def build_tester_context() -> str:
    """
    Build context for the tester agent.

    The tester needs:
    - The task specification (to know what behaviours to test).
    - The latest code (to understand what is actually implemented).
    - The reviewer's verdict (to know whether to focus on the happy path or edge cases).
    """
    task_spec = _read_file(TASKS_DIR / "todo_app.md", "Task Specification")
    code = _read_file(OUTPUT_DIR / "todo.py", "Latest Code (todo.py)")
    review = _read_file(OUTPUT_DIR / "review_verdict.txt", "Review Verdict")

    return (
        "You are a software tester. Generate a shell test script for the todo app.\n\n"
        + task_spec
        + "\n"
        + code
        + "\n"
        + review
        + "\nWrite a bash script (test_todo.sh) that exercises all four commands.\n"
        "Output ONLY the raw bash script — no markdown fences, no explanation.\n"
        "The file will be saved as workspace/output/test_todo.sh automatically.\n"
    )
