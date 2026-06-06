# Collab MCP Server

**Cross-agent brainstorming for Claude Code, Codex, Antigravity — and any CLI agent you add.**

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![MCP](https://img.shields.io/badge/protocol-MCP-purple.svg)](https://modelcontextprotocol.io/)

A lightweight [MCP](https://modelcontextprotocol.io/) server that gives Claude Code, OpenAI Codex, and Google Antigravity a shared scratchpad so context is never lost when you switch between agents. You direct the conversation — ask for second (and third) opinions, have one agent implement another's idea, or run all three in parallel.

New agents are registered by editing a single JSON config file. No code changes. No server restarts.

---

## Why This Exists

AI coding agents are most useful when they **disagree**. Claude, Codex, and Antigravity have different training mixes, reasoning styles, and blind spots. Getting all three to weigh in on the same problem — and accumulating that context in a single thread — yields better designs and catches more bugs than any single agent alone.

The problem: agents don't share context by default. You end up copy-pasting ideas across terminal windows and losing the thread of the conversation.

Collab solves this with a shared markdown file that every agent reads and writes through MCP tools. The thread is plain text, git-friendly, and completely transparent — no black boxes.

---

## Architecture

```
You (human director)
 │
 ├── Terminal 1 ──► Claude Code ──MCP──┐
 │                                     ▼
 ├── Terminal 2 ──► Codex ─────MCP───► collab/server.py
 │                                     ▲        │
 └── Terminal 3 ──► Antigravity ─MCP───┘        │
                                                 ▼
                                    <project>/collab/THREAD.md
```

All agents connect to the same MCP server, which manages one or more shared markdown threads per project. Entries are timestamped and tagged by agent name.

A single agent (e.g. Claude) can also **dispatch prompts to other agents** via `collab_ask` — the server shells out to the target CLI, feeds it the full thread as context, and captures its reply back into the thread. No need to leave your Claude terminal.

---

## Prerequisites

- **Python 3.10+** with the `mcp` package
- One or more of: **Claude Code CLI** (Anthropic), **Codex CLI** (OpenAI), **Antigravity CLI** (`agy`, Google)

```bash
pip install mcp
```

---

## Installation

```bash
git clone git@github.com:siavashmonfared/agentic-tools.git
cd agentic-tools/collab-mcp
./install.sh
```

The install script automatically:

1. Checks for Python + MCP SDK (installs if missing)
2. Registers the MCP server globally for each detected agent
3. Installs the `/collab` slash command for Claude Code
4. Installs the `collab` skill for Codex

**Restart your agents after installing** to pick up the new MCP server.

---

## The Agent Registry (`agents.json`)

External CLI agents that `collab_ask` can dispatch to are defined in `agents.json`, next to `server.py`. The file is re-read on every call, so edits take effect **without restarting the server**.

```json
{
  "agents": {
    "codex": {
      "display_name": "Codex",
      "aliases": ["openai", "gpt"],
      "cmd": ["codex", "exec", "--skip-git-repo-check", "-"],
      "input_mode": "stdin",
      "timeout_s": 1800,
      "enabled": true
    },
    "antigravity": {
      "display_name": "Antigravity",
      "aliases": ["agy", "gemini", "google"],
      "cmd": ["agy", "--print", "--dangerously-skip-permissions"],
      "input_mode": "stdin",
      "timeout_s": 1800,
      "enabled": true
    }
  }
}
```

| Field | Description |
|---|---|
| `display_name` | How the agent is tagged in the thread (`## ... -- Antigravity`) |
| `aliases` | Alternate names for `collab_ask` (case-insensitive) |
| `cmd` | CLI invocation as a token list. The CLI must print its answer to stdout. |
| `input_mode` | `"stdin"` (prompt piped to stdin) or `"arg"` (prompt appended as final argument, or substituted for a `{prompt}` token) |
| `timeout_s` | Default per-call timeout (overridable per call) |
| `enabled` | `false` hides an agent without deleting its entry |

**To add a new agent** (e.g. a local Ollama model, another cloud CLI): add an entry to `agents.json`. That's all — `collab_ask` and `collab_check` work with it immediately.

---

## Usage

### Workflow 1: Single Terminal (one agent orchestrates the rest)

Stay in Claude Code. Use natural language — Claude calls other agents via `collab_ask`:

```
You:    /collab
Claude: No active thread. What topic?
You:    How should we structure the auth module?
Claude: [starts thread, shares its analysis]
You:    Ask Codex and Antigravity what they think
Claude: [dispatches both CLIs, captures responses into thread]
You:    I like Codex's event-driven approach. Implement it.
Claude: [records decision, implements Codex's idea]
```

### Workflow 2: Multiple Terminals (parallel independent sessions)

Open one terminal per agent. Each works independently; each sees the full conversation history via `collab_read`. Switch terminals at any point — the thread is the source of truth.

---

## MCP Tools Reference

| Tool | Arguments | Description |
|---|---|---|
| `collab_start` | `topic`, `thread?`, `project_dir?` | Start a new brainstorm thread |
| `collab_read` | `thread?`, `project_dir?` | Read the current thread (call this at session start) |
| `collab_append` | `message`, `agent`, `thread?`, `project_dir?` | Add a contribution (auto-timestamped) |
| `collab_decide` | `decision`, `thread?`, `project_dir?` | Record a user decision |
| `collab_get_since` | `agent`, `thread?`, `project_dir?` | Get all entries since an agent's last post |
| `collab_list` | `project_dir?` | List all threads in the project |
| `collab_search` | `query`, `project_dir?` | Full-text search across all threads |
| `collab_agents` | `project_dir?` | List registered agents and their PATH status |
| `collab_ask` | `agent`, `prompt`, `thread?`, `project_dir?`, `timeout_s?` | Dispatch a prompt to any registered agent, capture its reply |
| `collab_check` | `agent`, `thread?`, `project_dir?`, `tail_chars?` | Tail the active (or most recent) log for any agent |
| `collab_ask_codex` | `prompt`, `thread?`, `project_dir?`, `timeout_s?` | Shorthand for `collab_ask(agent="codex", ...)` |
| `collab_check_codex` | `thread?`, `project_dir?`, `tail_chars?` | Shorthand for `collab_check(agent="codex", ...)` |
| `collab_ask_antigravity` | `prompt`, `thread?`, `project_dir?`, `timeout_s?` | Shorthand for `collab_ask(agent="antigravity", ...)` |
| `collab_check_antigravity` | `thread?`, `project_dir?`, `tail_chars?` | Shorthand for `collab_check(agent="antigravity", ...)` |

**Notes:**

- `agent` on `collab_ask` / `collab_check` accepts any name or alias from `agents.json` (e.g. `"agy"`, `"gemini"`, `"gpt"`).
- `thread` defaults to `"THREAD"` (i.e. `collab/THREAD.md`). Pass a name to maintain multiple threads per project.
- `project_dir` defaults to the agent's working directory.
- `timeout_s` defaults to the value in `agents.json`. Output streams to `<project>/collab/_<agent>_logs/` during execution, so **partial output survives timeouts and non-zero exits** — it is appended to the thread with a marker rather than discarded.

---

## Thread Format

Threads are plain markdown files written to `<project>/collab/`:

```markdown
# Collaboration: Auth module architecture

Started: 2026-04-14 10:00

---

## 2026-04-14 10:01 -- Claude

I'd suggest a middleware-based approach with JWT validation at the edge...

## 2026-04-14 10:05 -- Codex

Building on Claude's middleware idea, I'd use an event-driven pattern for
audit events so auth decisions don't block the hot path...

## 2026-04-14 10:08 -- Antigravity

Both approaches work, but consider a hybrid: edge validation for the hot
path, event bus for audit and revocation signals...

## 2026-04-14 10:10 -- User

**DECISION**: Going with the hybrid Antigravity proposed.
```

---

## How It Works

1. Each agent connects to `server.py` via MCP (stdio transport).
2. The server reads/writes plain markdown files in `<project>/collab/`.
3. When an agent calls `collab_ask`, the server looks up the target in `agents.json`, builds the command (stdin or arg mode), spawns the CLI with the full thread as context, and streams stdout to a timestamped log under `<project>/collab/_<agent>_logs/`. A `_latest.log` pointer per thread lets `collab_check` tail a live run from a watchdog subagent.
4. On completion, timeout, or non-zero exit, whatever was captured is appended to the thread (with a failure marker when applicable).

**No daemon. No database. No network calls** beyond the agent CLIs themselves. Just a Python script that manages markdown files and subprocesses.

---

## Extending to Other Agents

1. Add an entry to `agents.json` (no code changes, no restart required).
2. The agent's CLI must accept a prompt (via stdin or as a final argument) and print its response to stdout.
3. `collab_ask` / `collab_check` work with it immediately. The per-agent log directory is created on first use.

Any MCP-capable agent can also join threads directly by registering the server in its own MCP config and calling `collab_append(message, agent="AgentName")`.

---

## File Layout

```
collab-mcp/
├── server.py          # MCP server — all tools implemented here
├── agents.json        # Agent registry (re-read at runtime, no restart needed)
├── install.sh         # One-shot installer for Claude, Codex, and Antigravity
├── uninstall.sh       # Removes all registrations (project threads are preserved)
├── claude/
│   └── collab.md      # /collab slash command for Claude Code
└── codex/
    └── SKILL.md       # collab skill definition for Codex
```

---

## Uninstall

```bash
./uninstall.sh
```

Removes MCP server registrations and agent instruction files. Thread files in your project `collab/` directories are **not** removed.

---

## License

MIT
