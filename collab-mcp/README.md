# Collab MCP Server

**Multi-agent collaboration between Claude Code and Codex via a shared brainstorm thread.**

A lightweight [MCP](https://modelcontextprotocol.io/) server that gives both Claude Code and OpenAI Codex CLI shared tools for reading and writing to a common conversation thread. You direct the conversation -- switch between agents, ask for second opinions, and have one agent implement another's ideas.

No per-project configuration. Install once, use everywhere.

## Architecture

```
You (human director)
 |
 |── Terminal 1 ──► Claude Code ──MCP──┐
 |                                     ▼
 |                              collab/server.py
 |                                     │
 |── Terminal 2 ──► Codex ─────MCP─────┘
                                       │
                                       ▼
                              <project>/collab/THREAD.md
```

Both agents connect to the same MCP server, which manages a shared markdown thread per project. Entries are timestamped and tagged by agent name. The thread file is plain markdown -- human-readable, git-friendly, and editable by hand.

## Prerequisites

- **Python 3.10+** with the `mcp` package
- **Claude Code CLI** (Anthropic) and/or **Codex CLI** (OpenAI)

```bash
pip install mcp
```

## Quick Start

```bash
git clone git@github.com:siavashmonfared/agentic-tools.git
cd agentic-tools/collab-mcp
./install.sh
```

The install script automatically:
1. Checks for Python + MCP SDK (installs if missing)
2. Registers the MCP server globally for Claude Code
3. Registers the MCP server globally for Codex
4. Installs the `/collab` slash command for Claude Code
5. Installs the `collab` skill for Codex

**Restart both Claude Code and Codex after installing** to pick up the new MCP server.

## What Gets Installed

| Component | Location | Purpose |
|---|---|---|
| MCP server | `<repo>/server.py` (runs in place) | Shared tool server for both agents |
| Claude slash command | `~/.claude/commands/collab.md` | `/collab` entry point |
| Claude MCP registration | `~/.claude.json` (user scope) | Global server config |
| Codex skill | `~/.codex/skills/collab/SKILL.md` | Auto-loaded collaboration protocol |
| Codex MCP registration | `~/.codex/config.toml` | Global server config |

## Usage

### Workflow 1: Single Terminal (Claude orchestrates Codex)

Stay in Claude Code. Use natural language -- Claude calls Codex automatically via the `collab_ask_codex` tool:

```
You:    /collab
Claude: No active thread. What topic?
You:    How should we structure the auth module?
Claude: [starts thread, shares its analysis]
You:    Ask Codex what it thinks
Claude: [calls Codex CLI, captures response into thread]
You:    I like Codex's event-driven approach. Implement it.
Claude: [records decision, implements Codex's idea]
```

### Workflow 2: Two Terminals (parallel sessions)

Both agents run independently, sharing context through the thread:

1. **Terminal 1 (Claude Code):** Type `/collab` to start or catch up on a thread
2. **Terminal 2 (Codex):** Mention "collab", "Claude", or "brainstorm" -- Codex reads the thread via its skill
3. Switch back and forth. Each agent sees the full history when it catches up.

### Example Prompts

**In Claude Code:**
```
/collab                                    # Start or catch up
"Ask Codex for a second opinion on X"      # Invoke Codex from Claude
"What did Codex say?"                      # Read Codex's latest
"I like Codex's approach, implement it"    # Record decision + act
"Start a new thread about Y"              # Multiple threads per project
```

**In Codex:**
```
"Catch up on the collab thread"            # Read thread
"What did Claude propose?"                 # See Claude's entries
"I think we should try a different approach..."  # Appends to thread
```

## MCP Tools Reference

All tools are available to both agents via the shared MCP server:

| Tool | Args | Description |
|---|---|---|
| `collab_start` | `topic`, `thread?`, `project_dir?` | Start a new brainstorm thread |
| `collab_read` | `thread?`, `project_dir?` | Read the current thread |
| `collab_append` | `message`, `agent`, `thread?`, `project_dir?` | Add a contribution (auto-timestamped) |
| `collab_decide` | `decision`, `thread?`, `project_dir?` | Record a user decision |
| `collab_get_since` | `agent`, `thread?`, `project_dir?` | Get entries since an agent's last post |
| `collab_list` | `project_dir?` | List all threads in the project |
| `collab_search` | `query`, `project_dir?` | Search across threads |
| `collab_ask_codex` | `prompt`, `thread?`, `project_dir?`, `timeout_s?` | Send prompt to Codex CLI, stream response to log, capture into thread |
| `collab_check_codex` | `thread?`, `project_dir?`, `tail_chars?` | Tail the active/last Codex log for a watchdog subagent |

- `thread` defaults to `"THREAD"` (i.e., `collab/THREAD.md`). Pass a name to use multiple threads.
- `project_dir` defaults to the agent's current working directory.
- `agent` should be `"Claude"` or `"Codex"` -- set automatically by each agent's skill/command.
- `timeout_s` on `collab_ask_codex` defaults to `1800` (30 min). Codex output streams to a log file under `<project>/collab/_codex_logs/` during execution, so partial output survives timeouts and non-zero exits -- it's appended to the thread with a timeout marker rather than discarded.
- `collab_check_codex` returns the tail of the most recent Codex log for a thread. Useful when a watchdog subagent wants to monitor progress while `collab_ask_codex` is still running, or to inspect a prior run after the fact.

## Thread Format

Threads are plain markdown files in `<project>/collab/`:

```markdown
# Collaboration: Auth module architecture

Started: 2026-04-14 10:00

---

## 2026-04-14 10:01 -- Claude

I'd suggest a middleware-based approach with JWT validation at the edge...

## 2026-04-14 10:05 -- Codex

Building on Claude's middleware idea, I'd use an event-driven pattern
where auth events propagate through a message bus...

## 2026-04-14 10:10 -- User

**DECISION**: Going with Codex's event-driven approach.

## 2026-04-14 10:12 -- Claude

Implementing the event-driven auth module based on Codex's design...
```

### Multiple Threads

You can run multiple threads in the same project:

```
"Start a new thread called 'api-design'"   → collab/api-design.md
"Start a thread about testing strategy"     → collab/testing_strategy.md
"List all threads"                          → shows all active threads
"Search for 'authentication' across threads"
```

## How It Works Under the Hood

1. **Claude Code** connects to `server.py` via MCP (stdio transport, registered in `~/.claude.json`)
2. **Codex** connects to the same `server.py` via MCP (stdio transport, registered in `~/.codex/config.toml`)
3. Both agents get the same 9 tools. The server reads/writes plain markdown files in `<project>/collab/`
4. When Claude calls `collab_ask_codex`, the server spawns `codex exec --skip-git-repo-check` and streams its stdout to a log file under `<project>/collab/_codex_logs/` so partial output survives timeouts. On success, timeout, or non-zero exit, whatever was captured is appended to the thread (with a marker on failure). A `_latest.log` pointer per thread lets `collab_check_codex` tail the active run from a watchdog subagent.
5. Each agent has instructions (Claude: `/collab` command; Codex: `collab` skill) telling it the protocol -- when to read, when to append, how to tag entries

**No daemon, no database, no network calls.** Just a Python script that manages markdown files.

## Extending to Other Agents

The server is agent-agnostic. Any MCP-capable agent can join by:

1. Registering the server in its MCP config
2. Using `collab_append(message, agent="AgentName")` with a unique agent name
3. Following the protocol: read on start, append key ideas, respect decisions

The `collab_ask_codex` and `collab_check_codex` tools are Codex-specific, but the other 7 tools work with any agent.

## Uninstall

```bash
./uninstall.sh
```

Removes the MCP server registrations and agent instructions. Thread files in your projects (`collab/` directories) are preserved.

## Manual Installation

If you prefer not to use the install script:

**Claude Code:**
```bash
claude mcp add --transport stdio --scope user collab -- python3 /path/to/server.py
cp claude/collab.md ~/.claude/commands/collab.md
```

**Codex:**
```bash
codex mcp add collab -- python3 /path/to/server.py
mkdir -p ~/.codex/skills/collab
cp codex/SKILL.md ~/.codex/skills/collab/SKILL.md
```

## License

MIT
