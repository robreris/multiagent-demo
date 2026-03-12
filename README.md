# multiagent-demo

A minimal, well-commented template for building LLM-based multi-agent orchestration
pipelines. A **planner** LLM (Anthropic API) decides which specialist agent to invoke
next; each agent runs as a subprocess (`claude --print` or `codex exec`). The loop
continues until the planner signals done or escalates for human review.

The included demo task is a Python command-line todo app — simple enough to finish in
one pipeline run, complex enough to exercise the full writer → reviewer → tester loop.

---

## How the pipeline works

```
run_pipeline.py
      │
      ├─ load workspace/state.json
      │
      ├─ Planner.decide()          ← Anthropic API call (claude-sonnet-4-5)
      │    returns { action, reason, context_notes }
      │
      ├─ Runner.run(action)         ← subprocess
      │    run_writer   → claude --print   → workspace/output/todo.py
      │    run_reviewer → claude --print   → workspace/output/review_verdict.txt
      │    run_tester   → codex exec       → workspace/output/test_todo.sh
      │
      ├─ update + save state.json
      │
      └─ repeat until "done" or "escalate"
```

State and all agent output accumulate in `workspace/`. Nothing is deleted between
runs, so you can inspect every intermediate artifact after the pipeline finishes.

---

## Repository layout

```
multiagent-demo/
├── run_pipeline.py          # Entry point — run this
├── config.py                # All paths, model names, timeouts
├── context_builder.py       # Reads workspace files → formatted prompt strings
├── requirements.txt         # pip dependencies (just: anthropic)
├── CLAUDE.md                # Project conventions enforced by the reviewer
│
├── orchestrator/
│   ├── planner.py           # Anthropic API call → JSON action decision
│   └── runner.py            # Spawns claude/codex subprocesses, saves output
│
├── agents/
│   ├── writer.py            # Builds the writer agent's full prompt
│   ├── reviewer.py          # Builds the reviewer agent's full prompt
│   └── tester.py            # Builds the tester agent's full prompt
│
├── prompts/
│   ├── orchestrator_system.txt   # Rules the planner LLM follows
│   ├── writer_system.txt         # Writer persona + output format constraints
│   ├── reviewer_system.txt       # Reviewer checklist + JSON response format
│   └── tester_system.txt         # Tester persona + bash script constraints
│
└── workspace/
    ├── state.json           # Pipeline state — reset this to re-run
    ├── tasks/
    │   └── todo_app.md      # The task spec the agents work from
    └── output/              # All agent-generated files appear here at runtime
```

---

## Prerequisites

### 1. Python

Python 3.8 or newer. Check with:

```bash
python3 --version
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

This installs the `anthropic` SDK, which is the only dependency.

### 3. Anthropic API key

The planner makes real Anthropic API calls. Get a key at
[console.anthropic.com](https://console.anthropic.com) and export it:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

Add this to your shell profile (`~/.bashrc`, `~/.zshrc`, etc.) to avoid repeating it.

### 4. Claude Code CLI

The writer and reviewer agents are invoked as `claude --print`. Install it with:

```bash
npm install -g @anthropic-ai/claude-code
```

Verify it is on your PATH:

```bash
claude --version
```

Log in if prompted:

```bash
claude login
```

### 5. Codex CLI (for the tester agent)

The tester agent is invoked as `codex exec`. Install it with:

```bash
npm install -g @openai/codex
```

Verify:

```bash
codex --version
```

Codex requires an OpenAI API key:

```bash
export OPENAI_API_KEY="sk-..."
```

> **Note:** If you don't have a Codex/OpenAI key, you can make the tester use
> `claude --print` instead. In `orchestrator/runner.py`, change `_run_tester` to
> call `self._invoke_claude(prompt)` instead of `self._invoke_codex(prompt)`.

---

## Running the demo (todo app)

With all prerequisites met, simply run:

```bash
cd multiagent-demo
python3 run_pipeline.py
```

The pipeline will run 3–5 LLM calls and finish in under a minute (plus subprocess
time). On success you'll see:

```
============================================================
  Pipeline finished — status: DONE
  Total iterations: 1
  History entries:  4
============================================================
```

Generated files in `workspace/output/`:

| File | Written by | Contents |
|------|-----------|---------|
| `todo.py` | writer | The finished todo app |
| `review_verdict.txt` | reviewer | JSON approval/rejection verdict |
| `test_todo.sh` | tester | Bash test script |
| `*_prompt_*.txt` | runner | Timestamped prompt logs (for debugging) |

---

## Adapting this template for a new project

Follow these steps to replace the todo app task with your own.

### Step 1 — Write your task spec

Create a new file in `workspace/tasks/`. Model it on `todo_app.md`:

- **Overview**: what to build and why.
- **Detailed requirements**: commands, APIs, data formats, etc.
- **Acceptance criteria**: a numbered list the reviewer checks against.
  Be explicit — vague criteria lead to weak reviews.

```bash
cp workspace/tasks/todo_app.md workspace/tasks/my_task.md
# edit my_task.md
```

You can work with Claude or Codex at this step to refine and build out
the spec. Both have 'plan' modes for just this purpose. Best practices:

- **Claude**: https://code.claude.com/docs/en/best-practices
- **Codex**: https://developers.openai.com/codex/learn/best-practices/


### Step 2 — Update `workspace/state.json`

Change `current_task` to match your new task name:

```json
{
  "current_task": "my_task",
  "current_agent": null,
  "iteration": 0,
  "max_iterations": 3,
  "status": "pending",
  "history": []
}
```

The `max_iterations` field controls how many write → review cycles the planner
is allowed before it escalates. Increase it for harder tasks.

### Step 3 — Update `context_builder.py`

`build_writer_context()`, `build_reviewer_context()`, and `build_tester_context()`
each hardcode the filename `todo_app.md`. Update them to point to your new task
file (or make the filename dynamic by reading it from `state.json`).

### Step 4 — Update `CLAUDE.md`

`CLAUDE.md` defines the conventions the reviewer enforces. Replace the todo app
rules with your own project's conventions: language, libraries, file layout,
code style, and the acceptance criteria the reviewer should check.

### Step 5 — Update the system prompts

Review each file in `prompts/` and adjust them for your task:

- **`writer_system.txt`**: Change the output format rules if your writer should
  produce something other than a single Python file (e.g. multiple files, a
  different language, a config, etc.).
- **`reviewer_system.txt`**: Replace the checklist items with your project's
  acceptance criteria. The more specific this checklist is, the better the
  reviewer performs.
- **`tester_system.txt`**: Update the test coverage requirements to match your
  new task's commands and edge cases.
- **`orchestrator_system.txt`**: The decision rules here are generic and usually
  don't need changing unless you're adding new agent roles.

### Step 6 — (Optional) Add or remove agent roles

The pipeline ships with three roles: writer, reviewer, tester. To add a new role
(e.g. a "documenter"):

1. Add `build_documenter_prompt()` in `agents/documenter.py`.
2. Add `_run_documenter()` and `_invoke_*()` in `orchestrator/runner.py`.
3. Add `"run_documenter"` as a valid action in `orchestrator/planner.py`'s dispatch.
4. Add `prompts/documenter_system.txt`.
5. Update `orchestrator_system.txt` to tell the planner when to use it.

### Step 7 — Reset state and run

Before every fresh run, reset `workspace/state.json` to the initial state (as in
Step 2 above). Then:

```bash
python3 run_pipeline.py
```

---

## Troubleshooting

**`ANTHROPIC_API_KEY is not set`**
Export the key in your shell: `export ANTHROPIC_API_KEY="sk-ant-..."`

**`[Planner] WARNING: Could not parse planner response`**
The planner LLM returned its JSON wrapped in markdown fences. The code strips
these automatically. If you still see this, check `workspace/output/*_prompt_*.txt`
to see the raw response and adjust the system prompt to be more explicit.

**`[claude] Command not found`**
Claude Code is not installed or not on your PATH. Run `npm install -g @anthropic-ai/claude-code`.

**`[codex] Command not found`**
Codex CLI is not installed. Run `npm install -g @openai/codex`, or change
`_run_tester` to use `_invoke_claude` as described in the prerequisites section.

**Pipeline keeps escalating**
Read `workspace/state.json` — the `history` array shows each decision and the
planner's reasoning. Check the `output_preview` field of the last entry to see
what the agent actually returned. Prompt logs in `workspace/output/` contain the
full input each agent received.

**Re-running after a partial run**
If the pipeline stopped mid-way and you want to restart from scratch:
```bash
# Reset state
cat > workspace/state.json << 'EOF'
{
  "current_task": "todo_app",
  "current_agent": null,
  "iteration": 0,
  "max_iterations": 3,
  "status": "pending",
  "history": []
}
EOF

# Optionally clear previous output
rm -f workspace/output/todo.py workspace/output/review_verdict.txt \
       workspace/output/rejection_notes.txt workspace/output/test_todo.sh
```

---

## Key design decisions (and how to change them)

| Decision | Where | How to change |
|----------|-------|---------------|
| Planner model | `config.py` → `PLANNER_MODEL` | Swap to any Anthropic model ID |
| Subprocess timeout | `config.py` → `SUBPROCESS_TIMEOUT` | Increase for slow tasks (seconds) |
| Max iterations | `config.py` → `MAX_ITERATIONS` or `state.json` | Higher = more retry attempts |
| Agent CLI tool | `orchestrator/runner.py` | Change `_invoke_claude` / `_invoke_codex` |
| Reviewer output format | `prompts/reviewer_system.txt` | JSON now; plain text also works with fallback |
