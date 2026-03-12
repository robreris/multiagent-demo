"""
run_pipeline.py — Entry point for the multiagent-demo orchestration pipeline.

Usage:
    python run_pipeline.py

What this script does:
  1. Loads the current pipeline state from workspace/state.json.
  2. Calls the Planner (an LLM) to decide the next action.
  3. Calls the Runner to execute that action (spawns a subprocess agent).
  4. Updates state.json with the result.
  5. Repeats until the planner returns "done" or "escalate".

The main loop is intentionally simple and linear so it's easy to follow.
All the interesting logic lives in orchestrator/planner.py (the LLM call)
and orchestrator/runner.py (the subprocess invocation).
"""

import json
import sys
from datetime import datetime

from config import STATE_FILE, MAX_ITERATIONS
from orchestrator.planner import Planner
from orchestrator.runner import Runner


def load_state() -> dict:
    """
    Read the current pipeline state from workspace/state.json.

    Returns the parsed JSON as a Python dict. If the file is missing or
    malformed, we abort early with a clear error rather than crashing later.
    """
    if not STATE_FILE.exists():
        print(f"ERROR: state file not found at {STATE_FILE}")
        print("Make sure you're running from the multiagent-demo/ directory.")
        sys.exit(1)
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def save_state(state: dict) -> None:
    """
    Write the updated pipeline state back to workspace/state.json.

    Pretty-prints with indent=2 so humans can read it between runs.
    """
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def update_state(state: dict, decision: dict, output: str) -> dict:
    """
    Apply a planner decision to the state dict and append to the history log.

    Args:
        state:    The current state dict (will be mutated in place).
        decision: The planner's JSON decision {action, reason, context_notes}.
        output:   The stdout captured from the agent subprocess.

    Returns:
        The updated state dict.
    """
    action = decision.get("action", "escalate")

    # Map action names → agent names for the state's current_agent field.
    agent_map = {
        "run_writer":   "writer",
        "run_reviewer": "reviewer",
        "run_tester":   "tester",
        "escalate":     "escalate",
        "done":         "done",
    }
    state["current_agent"] = agent_map.get(action, action)

    # Increment the iteration counter each time any agent action is recorded.
    # The counter reflects the total number of steps taken, not just writer passes.
    state["iteration"] += 1

    # Update the top-level status to reflect where we are.
    if action in ("escalate", "done"):
        state["status"] = action
    else:
        state["status"] = "in_progress"

    # Append a history entry so we can trace exactly what happened and when.
    state["history"].append({
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "action": action,
        "reason": decision.get("reason", ""),
        "context_notes": decision.get("context_notes", ""),
        # Store only the first 500 chars of output to keep state.json readable.
        "output_preview": (output or "")[:500],
    })

    return state


def main():
    """
    Run the orchestration pipeline loop.

    The loop continues until the planner signals 'done' or 'escalate',
    or until we hit max_iterations as a hard safety cap.
    """
    print("=" * 60)
    print("  multiagent-demo — Pipeline Starting")
    print("=" * 60)

    # Initialise the two core components.
    planner = Planner()   # makes Anthropic API calls
    runner = Runner()     # spawns claude/codex subprocesses

    latest_output = ""    # stdout from the most recent agent run

    while True:
        # --- Step 1: Load current state ---
        state = load_state()
        iteration = state.get("iteration", 0)
        status = state.get("status", "pending")

        print(f"\n[Pipeline] Iteration {iteration} | Status: {status}")

        # Hard cap: if we've somehow exceeded max_iterations without the
        # planner catching it, stop here to avoid an infinite loop.
        if iteration >= MAX_ITERATIONS and status not in ("done", "escalate"):
            print(f"[Pipeline] Hard cap reached ({MAX_ITERATIONS} iterations). Escalating.")
            state["status"] = "escalate"
            save_state(state)
            break

        # Stop conditions caught from previous iteration's state update.
        if status in ("done", "escalate"):
            break

        # --- Step 2: Ask the planner what to do ---
        decision = planner.decide(state, latest_output)
        action = decision.get("action", "escalate")
        reason = decision.get("reason", "")
        context_notes = decision.get("context_notes", "")

        print(f"[Pipeline] Planner decision: {action!r}")
        print(f"[Pipeline] Reason: {reason}")
        if context_notes:
            print(f"[Pipeline] Context notes: {context_notes}")

        # --- Step 3: Handle terminal actions (no subprocess needed) ---
        if action == "done":
            print("\n[Pipeline] Pipeline complete! All agents have finished.")
            state = update_state(state, decision, latest_output)
            save_state(state)
            break

        if action == "escalate":
            print("\n[Pipeline] Escalating — human review required.")
            print(f"  Reason: {reason}")
            state = update_state(state, decision, latest_output)
            save_state(state)
            break

        # --- Step 4: Run the agent subprocess ---
        if action in ("run_writer", "run_reviewer", "run_tester"):
            latest_output = runner.run(action, context_notes)
        else:
            print(f"[Pipeline] Unknown action {action!r}. Escalating.")
            decision["action"] = "escalate"
            decision["reason"] = f"Planner returned unknown action: {action!r}"
            state = update_state(state, decision, latest_output)
            save_state(state)
            break

        # --- Step 5: Save updated state for next iteration ---
        state = update_state(state, decision, latest_output)
        save_state(state)

        print(f"[Pipeline] State saved. Moving to next iteration.")

    # Print final summary.
    state = load_state()
    print("\n" + "=" * 60)
    print(f"  Pipeline finished — status: {state['status'].upper()}")
    print(f"  Total iterations: {state['iteration']}")
    print(f"  History entries:  {len(state['history'])}")
    print("=" * 60)


if __name__ == "__main__":
    main()
