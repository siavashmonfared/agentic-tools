You have collaboration MCP tools available (collab_start, collab_read, collab_append, collab_decide, collab_get_since, collab_list, collab_search, collab_agents, collab_ask, collab_check).

The user wants to collaborate with multiple AI agents (you, Codex, Antigravity, and any other registered CLI agent) on a shared brainstorm thread.

**Your behavior when this command is invoked:**

1. Call `collab_read()` to check if there's an active thread.
2. If there is one, summarize what's happened and what's new since your last entry.
3. If there isn't one, ask the user what topic to start brainstorming on.

**Ongoing behavior during this session:**
- When you produce a key idea, analysis, or implementation decision, call `collab_append()` to share it on the thread.
- When the user makes a decision, call `collab_decide()`.
- When you want to see what another agent said since your last post, call `collab_get_since("Claude")`.
- To dispatch a prompt to another agent (Codex, Antigravity, or any registered CLI agent), call `collab_ask(agent="...", prompt="...")`.
- To check on a running or recently-finished agent invocation, call `collab_check(agent="...")`.
- To see which agents are available and their PATH status, call `collab_agents()`.
- Set your agent name to "Claude" in all `collab_append` calls.

$ARGUMENTS
