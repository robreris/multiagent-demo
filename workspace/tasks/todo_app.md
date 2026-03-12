# Task: Python Command-Line Todo App

## Overview

Build a single-file Python command-line todo list application. It must work with
pure Python stdlib — no external dependencies. Todos are stored persistently in
`~/.todos.json` between runs.

## Commands

The script is invoked as `python todo.py <command> [arguments]`.

### `add <text>`
Add a new todo item.
- `text` is a required string argument (the todo description).
- The new todo gets the next available integer ID (start from 1, increment by 1).
- `done` starts as `false`.
- Print: `Added todo #<id>: <text>`

**Example:**
```
$ python todo.py add "Buy groceries"
Added todo #1: Buy groceries
```

### `list`
Print all todos.
- Format each line as: `[<status>] #<id>  <text>`
  where `<status>` is `x` if done, space if not done.
- If there are no todos, print: `No todos yet.`

**Example:**
```
$ python todo.py list
[ ] #1  Buy groceries
[x] #2  Walk the dog
```

### `complete <id>`
Mark a todo as done.
- `id` is a required integer argument.
- Print: `Completed todo #<id>.`
- If the ID does not exist, print: `No todo with ID <id>.` and exit 1.

**Example:**
```
$ python todo.py complete 1
Completed todo #1.
```

### `delete <id>`
Remove a todo permanently.
- `id` is a required integer argument.
- Print: `Deleted todo #<id>.`
- If the ID does not exist, print: `No todo with ID <id>.` and exit 1.

**Example:**
```
$ python todo.py delete 1
Deleted todo #1.
```

## Data Format

`~/.todos.json` contains a JSON array of objects:

```json
[
  {"id": 1, "text": "Buy groceries", "done": false},
  {"id": 2, "text": "Walk the dog",  "done": true}
]
```

- IDs are assigned sequentially and are never reused after deletion.
  (The simplest approach: `max(existing_ids) + 1`, or `1` if the list is empty.)
- If `~/.todos.json` does not exist, treat it as an empty list and create it on
  the first write.

## Acceptance Criteria

The reviewer will check every item in this list. All must pass.

1. **All four commands work**: `add`, `list`, `complete`, `delete` behave
   exactly as described above.
2. **Persistence**: Data written by one invocation is visible in the next.
3. **Docstrings**: Every function (including any private helpers) has a docstring.
4. **Stdlib only**: No `import` of any third-party package.
5. **Graceful errors**:
   - Unknown command → print usage hint, exit 1.
   - Missing required argument → print usage hint, exit 1.
   - Invalid ID (not a number) → friendly message, exit 1.
   - ID not found → `No todo with ID <id>.`, exit 1.
6. **List format**: Each line is `[<x or space>] #<id>  <text>`.
7. **Single file**: Everything lives in `workspace/output/todo.py`.
