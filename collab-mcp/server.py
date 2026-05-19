#!/usr/bin/env python3
"""
Collab MCP Server — shared brainstorming scratchpad for multi-agent collaboration.

Enables Claude, Codex (and any MCP-capable agent) to read/write a shared
conversation thread so context is never lost when switching between agents.

Thread files live in <project>/collab/THREAD.md (or a named thread).
"""

import os
import json
import re
from datetime import datetime
from pathlib import Path
from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    "collab",
    instructions=(
        "Collaboration tools for multi-agent brainstorming. "
        "Use collab_read at session start to catch up on the thread. "
        "Use collab_append to share your key ideas, reactions, and implementations. "
        "Use collab_decide to record user decisions."
    ),
)


def _collab_dir(project_dir: str | None = None) -> Path:
    """Resolve the collab directory for the current project."""
    base = Path(project_dir) if project_dir else Path(os.getcwd())
    d = base / "collab"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _thread_path(thread: str | None = None, project_dir: str | None = None) -> Path:
    """Resolve path to a thread file."""
    name = thread or "THREAD"
    name = re.sub(r"[^a-zA-Z0-9_\-]", "_", name)
    return _collab_dir(project_dir) / f"{name}.md"


def _read_thread(thread: str | None = None, project_dir: str | None = None) -> str:
    p = _thread_path(thread, project_dir)
    if p.exists():
        return p.read_text()
    return ""


def _append_to_thread(
    content: str,
    agent: str,
    thread: str | None = None,
    project_dir: str | None = None,
) -> str:
    p = _thread_path(thread, project_dir)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    entry = f"\n## {ts} -- {agent}\n\n{content.strip()}\n"
    with open(p, "a") as f:
        f.write(entry)
    return f"Appended to {p.name} as {agent} at {ts}"


# ── Tools ────────────────────────────────────────────────────────────────────


@mcp.tool()
def collab_start(
    topic: str,
    thread: str | None = None,
    project_dir: str | None = None,
) -> str:
    """Start a new collaboration thread on a topic.

    Args:
        topic: The brainstorm topic or question.
        thread: Optional thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
    """
    p = _thread_path(thread, project_dir)
    if p.exists() and p.read_text().strip():
        return f"Thread {p.name} already exists. Use collab_read to catch up, or pick a new thread name."

    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    header = f"# Collaboration: {topic}\n\nStarted: {ts}\n\n---\n"
    p.write_text(header)

    instructions = _collab_dir(project_dir) / "AGENT_INSTRUCTIONS.md"
    if not instructions.exists():
        instructions.write_text(
            "# Multi-Agent Collaboration Protocol\n\n"
            "This project uses a shared collaboration thread for brainstorming\n"
            "between multiple AI agents (Claude, Codex, etc.) and the user.\n\n"
            "## Rules\n\n"
            "1. **At session start**: Read the thread file(s) in this `collab/` directory.\n"
            "2. **When you produce key ideas**: Append them to the thread.\n"
            "3. **Format**: Use markdown. Your entries will be auto-timestamped.\n"
            "4. **Decisions**: The user records decisions. Respect them.\n"
            "5. **Be concise**: Other agents will read your entries. Don't pad.\n"
            "6. **React to others**: Reference other agents' ideas by name.\n\n"
            "## Thread format\n\n"
            "Each entry looks like:\n\n"
            "```\n"
            "## 2026-04-14 10:00 -- Claude\n\n"
            "Your contribution here...\n"
            "```\n\n"
            "If you have MCP tools available, use `collab_read` and `collab_append`.\n"
            "Otherwise, read/write the thread files directly.\n"
        )

    return f"Thread started: {p}\nTopic: {topic}\nAgent instructions: {instructions}"


@mcp.tool()
def collab_read(
    thread: str | None = None,
    project_dir: str | None = None,
) -> str:
    """Read the current collaboration thread. Call this at session start to catch up.

    Args:
        thread: Optional thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
    """
    content = _read_thread(thread, project_dir)
    if not content:
        return "No thread found. Use collab_start to begin."
    return content


@mcp.tool()
def collab_append(
    message: str,
    agent: str = "Claude",
    thread: str | None = None,
    project_dir: str | None = None,
) -> str:
    """Append a contribution to the collaboration thread.

    Use this to share ideas, reactions, analysis, or implementation notes.
    Entries are auto-timestamped.

    Args:
        message: Your contribution (markdown).
        agent: Your agent name (e.g. Claude, Codex, User).
        thread: Optional thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
    """
    if not _read_thread(thread, project_dir):
        return "No thread found. Use collab_start first."
    return _append_to_thread(message, agent, thread, project_dir)


@mcp.tool()
def collab_decide(
    decision: str,
    thread: str | None = None,
    project_dir: str | None = None,
) -> str:
    """Record a user decision in the thread. Use this when the user picks a direction.

    Args:
        decision: The decision made (e.g. 'Going with Codex's event-driven approach').
        thread: Optional thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
    """
    if not _read_thread(thread, project_dir):
        return "No thread found. Use collab_start first."
    return _append_to_thread(f"**DECISION**: {decision}", "User", thread, project_dir)


@mcp.tool()
def collab_get_since(
    agent: str,
    thread: str | None = None,
    project_dir: str | None = None,
) -> str:
    """Get all thread entries since this agent's last contribution.

    Useful for catching up on what happened while you were away.

    Args:
        agent: The agent name to look for (e.g. 'Claude').
        thread: Optional thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
    """
    content = _read_thread(thread, project_dir)
    if not content:
        return "No thread found."

    pattern = rf"^## .+ -- {re.escape(agent)}$"
    matches = list(re.finditer(pattern, content, re.MULTILINE))

    if not matches:
        return content

    last_pos = matches[-1].end()
    remainder = content[last_pos:].strip()
    if not remainder:
        return "Nothing new since your last entry."
    return remainder


@mcp.tool()
def collab_list(
    project_dir: str | None = None,
) -> str:
    """List all collaboration threads in the current project.

    Args:
        project_dir: Project directory (defaults to cwd).
    """
    d = _collab_dir(project_dir)
    threads = sorted(d.glob("*.md"))
    threads = [t for t in threads if t.name != "AGENT_INSTRUCTIONS.md"]
    if not threads:
        return "No threads found."

    result = []
    for t in threads:
        content = t.read_text()
        first_line = content.split("\n")[0] if content else ""
        topic = first_line.replace("# Collaboration: ", "").strip() or "(no topic)"
        entries = len(re.findall(r"^## \d{4}-\d{2}-\d{2}", content, re.MULTILINE))
        result.append(f"- **{t.stem}**: {topic} ({entries} entries)")

    return "\n".join(result)


@mcp.tool()
def collab_search(
    query: str,
    project_dir: str | None = None,
) -> str:
    """Search across all collaboration threads for a keyword or phrase.

    Args:
        query: Search term (case-insensitive).
        project_dir: Project directory (defaults to cwd).
    """
    d = _collab_dir(project_dir)
    threads = sorted(d.glob("*.md"))
    results = []

    for t in threads:
        content = t.read_text()
        entries = re.split(r"(?=^## \d{4})", content, flags=re.MULTILINE)
        for entry in entries:
            if query.lower() in entry.lower():
                results.append(f"### {t.stem}\n{entry.strip()}")

    if not results:
        return f"No matches for '{query}'."
    return "\n\n---\n\n".join(results)


@mcp.tool()
def collab_ask_codex(
    prompt: str,
    thread: str | None = None,
    project_dir: str | None = None,
    timeout_s: int = 1800,
) -> str:
    """Send a prompt to Codex CLI and capture its response into the thread.

    Streams stdout to a log file so partial output survives timeouts.
    On timeout or non-zero exit, appends whatever was captured rather
    than discarding it. Use collab_check_codex to monitor progress
    from a watchdog subagent.

    Requires the `codex` CLI to be installed and available on PATH.

    Args:
        prompt: The prompt to send to Codex.
        thread: Optional thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
        timeout_s: Max seconds to wait (default 1800 = 30 min).
    """
    import subprocess
    import time

    if not _read_thread(thread, project_dir):
        return "No thread found. Use collab_start first."

    thread_content = _read_thread(thread, project_dir)
    full_prompt = (
        "You are participating in a multi-agent collaboration. "
        "Here is the conversation thread so far:\n\n"
        f"---\n{thread_content}\n---\n\n"
        f"Now respond to this:\n{prompt}\n\n"
        "Be concise and direct. Reference other agents' ideas by name when relevant."
    )

    cwd = project_dir or os.getcwd()

    # Stream output to a log file in the collab dir so partial output
    # survives timeouts and can be read by collab_check_codex.
    log_dir = _collab_dir(project_dir) / "_codex_logs"
    log_dir.mkdir(exist_ok=True)
    ts_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
    thread_tag = re.sub(r"[^a-zA-Z0-9_\-]", "_", thread or "THREAD")
    log_path = log_dir / f"{thread_tag}_{ts_tag}.log"
    err_path = log_dir / f"{thread_tag}_{ts_tag}.err"

    # Also write a "latest" pointer so watchdogs can find it without args.
    latest_path = log_dir / f"{thread_tag}_latest.log"

    try:
        with open(log_path, "w") as log_f, open(err_path, "w") as err_f:
            proc = subprocess.Popen(
                ["codex", "exec", "--skip-git-repo-check", "-"],
                stdin=subprocess.PIPE,
                stdout=log_f,
                stderr=err_f,
                text=True,
                cwd=cwd,
            )
            # Write the "latest" pointer (plain text with absolute path).
            latest_path.write_text(str(log_path))

            # Send prompt and close stdin so codex can finish.
            assert proc.stdin is not None
            proc.stdin.write(full_prompt)
            proc.stdin.close()

            start = time.time()
            timed_out = False
            while True:
                rc = proc.poll()
                if rc is not None:
                    break
                if time.time() - start > timeout_s:
                    timed_out = True
                    proc.terminate()
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                    break
                time.sleep(1.0)

        # Read back whatever was captured (may be empty on immediate failure).
        stdout_text = log_path.read_text().strip() if log_path.exists() else ""
        stderr_text = err_path.read_text().strip() if err_path.exists() else ""

    except FileNotFoundError:
        return "Error: `codex` CLI not found on PATH."

    rc = proc.returncode

    if timed_out:
        note = (
            f"**[Codex partial output — timed out after {timeout_s}s]**\n\n"
            f"Log: `{log_path}`\n\n"
            f"{stdout_text or '(no output captured before timeout)'}"
        )
        _append_to_thread(note, "Codex", thread, project_dir)
        return (
            f"Codex timed out after {timeout_s}s. "
            f"Partial output ({len(stdout_text)} chars) appended to thread. "
            f"Log at {log_path}."
        )

    if rc != 0:
        note = (
            f"**[Codex exited with code {rc}]**\n\n"
            f"stderr:\n```\n{stderr_text[-2000:] if stderr_text else '(empty)'}\n```\n\n"
            f"stdout:\n{stdout_text or '(empty)'}"
        )
        _append_to_thread(note, "Codex", thread, project_dir)
        return f"Codex exited with code {rc}. Output appended to thread. Log at {log_path}."

    response = stdout_text or "(no output from Codex)"
    _append_to_thread(response, "Codex", thread, project_dir)
    return f"Codex responded and was captured in the thread:\n\n{response}"


@mcp.tool()
def collab_check_codex(
    thread: str | None = None,
    project_dir: str | None = None,
    tail_chars: int = 4000,
) -> str:
    """Check on a running or recently-finished Codex invocation.

    Reads the current contents of the most recent Codex log for the given
    thread. Useful for a watchdog subagent that wants to monitor progress
    while collab_ask_codex is still running, or to inspect a prior run.

    Args:
        thread: Thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
        tail_chars: Return only the last N characters of the log.
    """
    log_dir = _collab_dir(project_dir) / "_codex_logs"
    thread_tag = re.sub(r"[^a-zA-Z0-9_\-]", "_", thread or "THREAD")
    latest_ptr = log_dir / f"{thread_tag}_latest.log"

    if not latest_ptr.exists():
        return "No Codex runs found for this thread."

    log_path = Path(latest_ptr.read_text().strip())
    if not log_path.exists():
        return f"Log pointer exists but file missing: {log_path}"

    content = log_path.read_text()
    if len(content) > tail_chars:
        content = "…[truncated]…\n" + content[-tail_chars:]

    size_kb = log_path.stat().st_size / 1024
    mtime = datetime.fromtimestamp(log_path.stat().st_mtime).strftime("%H:%M:%S")

    return (
        f"Log: {log_path}\n"
        f"Size: {size_kb:.1f} KB | Last updated: {mtime}\n\n"
        f"--- content ---\n{content}"
    )


if __name__ == "__main__":
    mcp.run()
