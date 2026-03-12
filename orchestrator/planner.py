"""
orchestrator/planner.py — The "brain" of the pipeline.

The Planner makes a real Anthropic API call each iteration to decide what to
do next. It receives the current pipeline state and the latest agent output,
then returns a structured JSON decision.

Decision schema:
  {
    "action": "run_writer" | "run_reviewer" | "run_tester" | "escalate" | "done",
    "reason": "One-sentence explanation of why this action was chosen.",
    "context_notes": "Optional notes to pass along to the next agent."
  }

Why an LLM for planning?
  Rule-based orchestration (if approved → run tester, else → re-run writer) is
  simpler but brittle. An LLM planner can handle nuanced situations — e.g. if
  the reviewer approved but the tester found a bug, the planner can decide to
  send the code back to the writer with the tester's error as context.
"""

import json
import os
import anthropic

from config import PLANNER_MODEL, PLANNER_MAX_TOKENS, PROMPTS_DIR


class Planner:
    """Wraps the Anthropic API call that decides the next pipeline action."""

    def __init__(self):
        # The Anthropic client reads ANTHROPIC_API_KEY from the environment.
        # Fail fast here if the key is missing rather than deep in the loop.
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "ANTHROPIC_API_KEY is not set. Export it before running the pipeline."
            )
        self.client = anthropic.Anthropic(api_key=api_key)

        # Load the system prompt from disk once at startup.
        system_prompt_path = PROMPTS_DIR / "orchestrator_system.txt"
        self.system_prompt = system_prompt_path.read_text(encoding="utf-8").strip()

    def decide(self, state: dict, latest_output: str) -> dict:
        """
        Ask the planner LLM what to do next.

        Args:
            state: The current contents of state.json as a Python dict.
            latest_output: The stdout captured from the most recent agent run.

        Returns:
            A dict with keys: action, reason, context_notes.
            Falls back to {"action": "escalate", ...} if the response is not
            valid JSON so the pipeline never crashes on a bad LLM response.
        """
        # Build the user message: give the LLM all the context it needs.
        user_message = (
            "## Current Pipeline State\n"
            f"```json\n{json.dumps(state, indent=2)}\n```\n\n"
            "## Latest Agent Output\n"
            f"```\n{latest_output or '(no output yet)'}\n```\n\n"
            "Based on the state and the latest output, decide the next action.\n"
            "Respond with a single JSON object matching the schema in your system prompt.\n"
            "No markdown fences — raw JSON only."
        )

        print(f"[Planner] Calling {PLANNER_MODEL} to decide next action...")

        # Make the API call. We use a low max_tokens because decisions are small.
        response = self.client.messages.create(
            model=PLANNER_MODEL,
            max_tokens=PLANNER_MAX_TOKENS,
            system=self.system_prompt,
            messages=[{"role": "user", "content": user_message}],
        )

        raw_text = response.content[0].text.strip()
        print(f"[Planner] Raw response: {raw_text}")

        # Strip markdown code fences if the model wrapped its JSON in them.
        # e.g. ```json\n{...}\n``` → {...}
        if raw_text.startswith("```"):
            lines = raw_text.splitlines()
            # Drop the opening fence line (```json or ```) and any closing fence.
            lines = [l for l in lines[1:] if l.strip() != "```"]
            raw_text = "\n".join(lines).strip()

        # Parse the JSON decision. If it fails, escalate gracefully.
        try:
            decision = json.loads(raw_text)
            # Validate that required keys are present.
            if "action" not in decision:
                raise ValueError("Missing 'action' key in planner response.")
            return decision
        except (json.JSONDecodeError, ValueError) as exc:
            print(f"[Planner] WARNING: Could not parse planner response: {exc}")
            return {
                "action": "escalate",
                "reason": f"Planner returned non-JSON response: {exc}",
                "context_notes": raw_text,
            }
