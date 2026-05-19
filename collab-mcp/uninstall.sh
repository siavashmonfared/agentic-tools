#!/usr/bin/env bash
set -euo pipefail

echo "=== Collab MCP Server Uninstaller ==="
echo ""

if command -v claude &>/dev/null; then
    claude mcp remove --scope user collab 2>/dev/null && echo "[ok] Removed Claude MCP server" || echo "[skip] Claude MCP server not found"
    rm -f "$HOME/.claude/commands/collab.md" && echo "[ok] Removed /collab command"
fi

if command -v codex &>/dev/null; then
    codex mcp remove collab 2>/dev/null && echo "[ok] Removed Codex MCP server" || echo "[skip] Codex MCP server not found"
    rm -rf "$HOME/.codex/skills/collab" && echo "[ok] Removed Codex collab skill"
fi

echo ""
echo "Done. Thread files in project collab/ directories were not removed."
