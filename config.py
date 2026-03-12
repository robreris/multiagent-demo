"""
config.py — Central configuration for the multiagent-demo pipeline.

All paths, model names, and numeric limits live here so the rest of the
code never has magic strings or numbers scattered through it.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Directory layout
# ---------------------------------------------------------------------------

# Root of this project (the folder containing this file).
PROJECT_ROOT = Path(__file__).parent.resolve()

# workspace/ holds everything that changes at runtime.
WORKSPACE_DIR = PROJECT_ROOT / "workspace"

# tasks/ contains human-written task specifications (read-only at runtime).
TASKS_DIR = WORKSPACE_DIR / "tasks"

# output/ is where agents write generated files (todo.py, review notes, etc.).
OUTPUT_DIR = WORKSPACE_DIR / "output"

# state.json tracks the current pipeline status between planner calls.
STATE_FILE = WORKSPACE_DIR / "state.json"

# prompts/ holds system-prompt text files loaded at startup.
PROMPTS_DIR = PROJECT_ROOT / "prompts"

# ---------------------------------------------------------------------------
# Anthropic / model settings
# ---------------------------------------------------------------------------

# Model used by the planner to decide which agent to invoke next.
# Requires the ANTHROPIC_API_KEY environment variable to be set.
PLANNER_MODEL = "claude-sonnet-4-5"

# Maximum tokens the planner may generate in its JSON decision response.
# Decisions are small (action + reason + notes), so 512 is plenty.
PLANNER_MAX_TOKENS = 512

# ---------------------------------------------------------------------------
# Subprocess / runner settings
# ---------------------------------------------------------------------------

# How long (seconds) to wait for a claude or codex subprocess before killing it.
SUBPROCESS_TIMEOUT = 120

# CLI command used to invoke Claude Code for writer and reviewer agents.
# The --print flag makes Claude Code run non-interactively and print output.
CLAUDE_CMD = "claude"

# CLI command used to invoke Codex for the tester agent.
CODEX_CMD = "codex"

# ---------------------------------------------------------------------------
# Pipeline limits
# ---------------------------------------------------------------------------

# Maximum total number of agent steps before giving up.
# A normal successful run takes 3 steps (write → review → test), so this
# cap exists only to prevent runaway loops if the reviewer keeps rejecting.
MAX_ITERATIONS = 10
