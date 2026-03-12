"""
agents/writer.py — Builds the full prompt sent to the writer agent.

The writer's job: produce a complete Python implementation of the todo app.

Prompt architecture:
  1. System prompt (from prompts/writer_system.txt) — sets the agent's persona
     and hard constraints (stdlib only, docstrings, etc.).
  2. User context (from context_builder) — the task spec + any rejection notes.
  3. Extra context_notes from the planner — free-form guidance for this run.

The runner pipes the combined prompt into `claude --print` via stdin.
"""

from config import PROMPTS_DIR
from context_builder import build_writer_context


def build_writer_prompt(context_notes: str = "") -> str:
    """
    Assemble the complete prompt string for the writer agent subprocess.

    Args:
        context_notes: Optional guidance from the planner (e.g. "Focus on
                       fixing the error handling identified in the last review").

    Returns:
        A single string containing the system prompt, user context, and any
        extra planner notes. This is piped to `claude --print` via stdin.
    """
    # Load the system prompt that defines the writer agent's persona/rules.
    system_prompt_path = PROMPTS_DIR / "writer_system.txt"
    system_prompt = system_prompt_path.read_text(encoding="utf-8").strip()

    # Get the assembled user-turn context (task spec + rejection notes).
    user_context = build_writer_context()

    # If the planner added extra guidance, append it so the agent sees it.
    planner_notes_section = ""
    if context_notes:
        planner_notes_section = (
            "\n## Orchestrator Notes\n"
            f"{context_notes}\n"
        )

    # Combine everything into one prompt string.
    # Claude Code's --print mode treats stdin as the user message; the system
    # prompt is embedded as a header so the model sees it as authoritative.
    return (
        f"SYSTEM INSTRUCTIONS:\n{system_prompt}\n\n"
        "---\n\n"
        f"{user_context}"
        f"{planner_notes_section}"
    )
