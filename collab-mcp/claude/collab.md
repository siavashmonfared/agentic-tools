You have collaboration MCP tools available (collab_start, collab_read, collab_append, collab_decide, collab_get_since, collab_list, collab_search, collab_ask_codex).

The user wants to collaborate with multiple AI agents (you and Codex) on a shared brainstorm thread.

**Your behavior when this command is invoked:**

1. Call `collab_read()` to check if there's an active thread.
2. If there is one, summarize what's happened and what's new since your last entry.
3. If there isn't one, ask the user what topic to start brainstorming on.

**Ongoing behavior during this session:**
- When you produce a key idea, analysis, or implementation decision, call `collab_append()` to share it on the thread.
- When the user makes a decision, call `collab_decide()`.
- When you want to see what Codex said, call `collab_get_since("Claude")`.
- Set your agent name to "Claude" in all `collab_append` calls.

$ARGUMENTS
