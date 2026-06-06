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

AGY_CONFIG="$HOME/.gemini/antigravity-cli/mcp_config.json"
if [ -f "$AGY_CONFIG" ]; then
    python3 - "$AGY_CONFIG" <<'PYEOF' && echo "[ok] Removed Antigravity MCP server" || echo "[skip] Antigravity collab entry not found"
import json, sys, os
p = sys.argv[1]
try:
    cfg = json.load(open(p))
except Exception:
    sys.exit(1)
servers = cfg.get("mcpServers", {})
if "collab" in servers:
    del servers["collab"]
    json.dump(cfg, open(p, "w"), indent=2)
    sys.exit(0)
sys.exit(1)
PYEOF
fi

echo ""
echo "Done. Thread files in project collab/ directories were not removed."
