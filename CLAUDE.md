# multiagent-demo — Project Spec & Conventions

## Purpose
This project demonstrates a simple multi-agent orchestration loop using the
Anthropic API. A **planner** LLM decides which specialist agent to run next
(writer, reviewer, or tester). Each agent is invoked as a subprocess (Claude
Code or Codex). The loop continues until the reviewer approves the work or
the iteration limit is reached.

---

## Todo App Conventions (enforced by the reviewer agent)

The toy project being built is a Python command-line todo list application.
All agents must follow these rules when writing or reviewing code for it.

### Language & Dependencies
- **Pure Python stdlib only** — no third-party packages, no pip installs.
- Target Python 3.8+.

### Storage
- Todos are persisted to `~/.todos.json` (i.e. `os.path.expanduser("~/.todos.json")`).
- The JSON structure is a list of objects:
  ```json
  [
    {"id": 1, "text": "Buy milk", "done": false},
    ...
  ]
  ```
- The app must create `~/.todos.json` automatically if it does not exist.

### CLI Interface
The script must be invocable as `python todo.py <command> [args]` with these
four commands:
| Command | Usage | Description |
|---------|-------|-------------|
| `add`   | `python todo.py add "Buy milk"` | Adds a new todo |
| `list`  | `python todo.py list` | Prints all todos with their ID and status |
| `complete` | `python todo.py complete <id>` | Marks todo as done |
| `delete` | `python todo.py delete <id>` | Removes todo by ID |

### Code Style
- Every function must have a **docstring** explaining its purpose.
- Error handling must be clean: invalid IDs print a friendly message and exit
  with a non-zero code; no raw tracebacks exposed to the user.
- Keep the script in a single file: `workspace/output/todo.py`.

### Acceptance Criteria (reviewer checks these)
1. All four commands exist and work correctly.
2. Data persists between runs (read/write to `~/.todos.json`).
3. Every function has a docstring.
4. No third-party imports.
5. Graceful error messages for bad input (missing args, bad ID, etc.).
6. `list` output clearly shows ID, completion status, and text.
