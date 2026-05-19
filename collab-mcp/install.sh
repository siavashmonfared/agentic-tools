#!/usr/bin/env bash
set -euo pipefail

# ── Collab MCP Server Installer ─────────────────────────────────────────────
# Sets up multi-agent collaboration between Claude Code and Codex.
# Run: ./install.sh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVER_PATH="$SCRIPT_DIR/server.py"

echo "=== Collab MCP Server Installer ==="
echo ""

# ── Check dependencies ──────────────────────────────────────────────────────

if ! command -v python3 &>/dev/null; then
    echo "ERROR: python3 not found. Please install Python 3.10+."
    exit 1
fi

if ! python3 -c "import mcp" &>/dev/null; then
    echo "Installing MCP SDK..."
    pip3 install mcp
fi

echo "[ok] Python + MCP SDK available"

# ── Claude Code setup ───────────────────────────────────────────────────────

CLAUDE_INSTALLED=false

if command -v claude &>/dev/null; then
    echo ""
    echo "--- Claude Code ---"

    # Register MCP server (global, user scope)
    claude mcp add --transport stdio --scope user collab -- python3 "$SERVER_PATH" 2>/dev/null && \
        echo "[ok] MCP server registered for Claude Code" || \
        echo "[ok] MCP server already registered for Claude Code (or updated)"

    # Install slash command
    CLAUDE_COMMANDS_DIR="$HOME/.claude/commands"
    mkdir -p "$CLAUDE_COMMANDS_DIR"
    cp "$SCRIPT_DIR/claude/collab.md" "$CLAUDE_COMMANDS_DIR/collab.md"
    echo "[ok] /collab slash command installed"

    CLAUDE_INSTALLED=true
else
    echo ""
    echo "[skip] Claude Code CLI not found — skipping Claude setup"
    echo "       Install: https://docs.anthropic.com/en/docs/claude-code"
fi

# ── Codex setup ─────────────────────────────────────────────────────────────

CODEX_INSTALLED=false

if command -v codex &>/dev/null; then
    echo ""
    echo "--- Codex ---"

    # Register MCP server
    codex mcp add collab -- python3 "$SERVER_PATH" 2>/dev/null && \
        echo "[ok] MCP server registered for Codex" || \
        echo "[ok] MCP server already registered for Codex (or updated)"

    # Install skill
    CODEX_SKILLS_DIR="$HOME/.codex/skills/collab"
    mkdir -p "$CODEX_SKILLS_DIR"
    cp "$SCRIPT_DIR/codex/SKILL.md" "$CODEX_SKILLS_DIR/SKILL.md"
    echo "[ok] Collab skill installed for Codex"

    CODEX_INSTALLED=true
else
    echo ""
    echo "[skip] Codex CLI not found — skipping Codex setup"
    echo "       Install: https://github.com/openai/codex"
fi

# ── Summary ─────────────────────────────────────────────────────────────────

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Server:  $SERVER_PATH"
$CLAUDE_INSTALLED && echo "Claude:  /collab command ready (restart Claude Code to activate)"
$CODEX_INSTALLED  && echo "Codex:   collab skill ready (restart Codex to activate)"
echo ""
echo "Usage:"
echo "  1. Open Claude Code in any project directory"
echo "  2. Type /collab to start a brainstorm"
echo "  3. Open Codex in the same directory — mention 'collab' or 'Claude' and it catches up"
echo "  4. Both agents read/write collab/THREAD.md in the project"
echo ""
echo "To uninstall:  ./uninstall.sh"
