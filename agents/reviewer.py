"""
agents/reviewer.py — Builds the full prompt sent to the reviewer agent.

The reviewer's job: read the latest todo.py and check it against the
acceptance criteria defined in the task spec. It responds with either
APPROVED or REJECTED (with a bullet list of issues).

The reviewer is intentionally strict — it should not approve code that
partially meets the criteria. This forces the writer to do better work.
"""

from config import PROMPTS_DIR
from context_builder import build_reviewer_context


def build_reviewer_prompt(context_notes: str = "") -> str:
    """
    Assemble the complete prompt string for the reviewer agent subprocess.

    Args:
        context_notes: Optional guidance from the planner (e.g. "Pay special
                       attention to whether error messages are user-friendly").

    Returns:
        A single string to pipe into `claude --print` via stdin.
    """
    # Load the reviewer's system prompt (persona: senior engineer, strict criteria).
    system_prompt_path = PROMPTS_DIR / "reviewer_system.txt"
    system_prompt = system_prompt_path.read_text(encoding="utf-8").strip()

    # Get context: task spec + the latest code to review.
    user_context = build_reviewer_context()

    planner_notes_section = ""
    if context_notes:
        planner_notes_section = (
            "\n## Orchestrator Notes\n"
            f"{context_notes}\n"
        )

    return (
        f"SYSTEM INSTRUCTIONS:\n{system_prompt}\n\n"
        "---\n\n"
        f"{user_context}"
        f"{planner_notes_section}"
    )
