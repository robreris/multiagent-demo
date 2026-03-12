"""
agents/tester.py — Builds the full prompt sent to the tester agent.

The tester's job: generate a bash test script (test_todo.sh) that exercises
all four commands of the todo app. The tester runs *after* the reviewer has
approved the code, so it focuses on correctness and edge cases rather than
style or structure.

The tester agent is invoked via `codex exec`, which demonstrates that the
orchestrator can coordinate multiple different AI tools in one pipeline.
"""

from config import PROMPTS_DIR
from context_builder import build_tester_context


def build_tester_prompt(context_notes: str = "") -> str:
    """
    Assemble the complete prompt string for the tester agent subprocess.

    Args:
        context_notes: Optional guidance from the planner (e.g. "Make sure
                       to test deleting a non-existent ID").

    Returns:
        A single string passed to `codex exec` as the initial prompt.
    """
    # Load the tester's system prompt (persona: QA engineer, writes bash tests).
    system_prompt_path = PROMPTS_DIR / "tester_system.txt"
    system_prompt = system_prompt_path.read_text(encoding="utf-8").strip()

    # Get context: task spec + latest code + review verdict.
    user_context = build_tester_context()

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
