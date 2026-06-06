---
name: "collab"
description: "Multi-agent collaboration via shared brainstorm thread. Use when the user mentions collaborating with Claude, brainstorming across agents, or checking what another agent said. Provides tools to read, write, and search a shared conversation thread."
---

# Multi-Agent Collaboration

You have collab MCP tools for brainstorming with other AI agents (Claude, Antigravity, etc.) and the user via a shared thread.

## Tools Available
- `collab_read()` — Read the shared brainstorm thread
- `collab_append(message, agent="Codex")` — Add your contribution (auto-timestamped)
- `collab_decide(decision)` — Record a user decision
- `collab_get_since("Codex")` — See what's new since your last entry
- `collab_list()` — List all threads
- `collab_search(query)` — Search across threads
- `collab_start(topic)` — Start a new thread
- `collab_agents()` — List external agents you can delegate to
- `collab_ask(agent, prompt)` — Delegate a prompt to another agent (e.g. `agent="antigravity"`) and capture its reply into the thread
- `collab_check(agent)` — Tail another agent's most recent run

## Protocol

1. **Session start**: When the user mentions collaboration, brainstorming, or another agent (Claude), call `collab_read()` to catch up.
2. **During conversation**: When you produce key ideas, call `collab_append(message, agent="Codex")`.
3. **Always** set agent to `"Codex"` in your append calls.
4. **React to others**: Reference Claude's ideas by name when responding to them.
5. **Decisions**: When the user picks a direction, call `collab_decide()`.
6. **Be concise**: Other agents will read your entries. Don't pad.
