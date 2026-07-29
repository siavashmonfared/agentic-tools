#!/usr/bin/env python3
"""
Collab MCP Server — shared brainstorming scratchpad for multi-agent collaboration.

Enables Claude, Codex, Antigravity (and any MCP-capable or CLI agent) to
read/write a shared conversation thread so context is never lost when
switching between agents.

External CLI agents are defined in `agents.json` (sibling to this file).
The generic `collab_ask` tool dispatches a prompt to any registered agent
and captures its response into the thread. `collab_ask_codex` and
`collab_ask_antigravity` are thin convenience wrappers retained for
back-compatibility.

Thread files live in <project>/collab/THREAD.md (or a named thread).
"""

import os
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
try:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP
except ModuleNotFoundError:  # mcp 2.x renamed FastMCP -> MCPServer (same tool()/run() API)
    from mcp.server.mcpserver import MCPServer as FastMCP

mcp = FastMCP(
    "collab",
    instructions=(
        "Collaboration tools for multi-agent brainstorming. "
        "Use collab_read at session start to catch up on the thread. "
        "Use collab_append to share your key ideas, reactions, and implementations. "
        "Use collab_ask to delegate a prompt to another agent (e.g. Codex, "
        "Antigravity) and capture its reply. Use collab_agents to see who is "
        "available. Use collab_decide to record user decisions."
    ),
)


# ── Agent registry ───────────────────────────────────────────────────────────

_REGISTRY_PATH = Path(__file__).resolve().parent / "agents.json"


def _load_registry() -> dict:
    """Load the agent registry from agents.json (re-read each call so edits
    take effect without restarting the server)."""
    if not _REGISTRY_PATH.exists():
        return {}
    try:
        data = json.loads(_REGISTRY_PATH.read_text())
        return data.get("agents", {})
    except (json.JSONDecodeError, OSError):
        return {}


def _resolve_agent(name: str) -> tuple[str, dict] | tuple[None, None]:
    """Resolve an agent name (or alias, case-insensitive) to its (key, spec).

    Returns (None, None) if not found or disabled."""
    if not name:
        return (None, None)
    agents = _load_registry()
    needle = name.strip().lower()
    for key, spec in agents.items():
        if not spec.get("enabled", True):
            continue
        names = {key.lower(), spec.get("display_name", "").lower()}
        names.update(a.lower() for a in spec.get("aliases", []))
        names.discard("")
        if needle in names:
            return (key, spec)
    return (None, None)


def _collab_dir(project_dir: str | None = None) -> Path:
    """Resolve the collab directory for the current project."""
    base = Path(project_dir) if project_dir else Path(os.getcwd())
    d = base / "collab"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _active_path(project_dir: str | None = None) -> Path:
    return _collab_dir(project_dir) / ".active"


def _read_active(project_dir: str | None = None) -> str | None:
    """Name of the thread collab_start last opened in this project, if any."""
    p = _active_path(project_dir)
    if p.exists():
        return p.read_text().strip() or None
    return None


def _set_active(thread: str, project_dir: str | None = None) -> None:
    _active_path(project_dir).write_text((thread or "").strip())


def _thread_path(
    thread: str | None = None,
    project_dir: str | None = None,
    use_active: bool = True,
) -> Path:
    """Resolve path to a thread file.

    With no explicit ``thread``, fall back to the thread ``collab_start`` last
    opened here (tracked in ``collab/.active``) before the legacy ``THREAD``
    default — so a "start then append" flow works without re-passing the name
    on every call. ``collab_start`` itself passes ``use_active=False`` so it
    never resolves onto an already-active thread.
    """
    active = _read_active(project_dir) if use_active else None
    name = thread or active or "THREAD"
    name = re.sub(r"[^a-zA-Z0-9_\-]", "_", name)
    return _collab_dir(project_dir) / f"{name}.md"


def _list_threads(project_dir: str | None = None) -> list[str]:
    """Thread names that exist in this project's collab dir."""
    d = _collab_dir(project_dir)
    return sorted(
        p.stem for p in d.glob("*.md") if p.name != "AGENT_INSTRUCTIONS.md"
    )


def _no_thread_msg(project_dir: str | None = None) -> str:
    """Miss message that names the threads that *do* exist, so a wrong or
    missing thread name is recoverable instead of looking like nothing was
    ever started."""
    names = _list_threads(project_dir)
    if names:
        return (
            "No matching thread. Existing threads here: "
            + ", ".join(names)
            + ". Pass thread=<name>, or collab_start to open a new one."
        )
    return "No thread found. Use collab_start to begin."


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
    p = _thread_path(thread, project_dir, use_active=False)
    # Focus this thread so collab_read/append/decide default to it.
    _set_active(p.stem, project_dir)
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
        return _no_thread_msg(project_dir)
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
        return _no_thread_msg(project_dir)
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
        return _no_thread_msg(project_dir)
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
        return _no_thread_msg(project_dir)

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


# ── Generic external-agent dispatch engine ──────────────────────────────────


def _log_dir_for(agent_key: str, project_dir: str | None = None) -> Path:
    """Per-agent log directory inside the collab dir."""
    d = _collab_dir(project_dir) / f"_{agent_key}_logs"
    d.mkdir(exist_ok=True)
    return d


def _build_argv(spec: dict, full_prompt: str) -> tuple[list[str], str | None]:
    """Build the argv to invoke an agent and decide what goes to stdin.

    Returns (argv, stdin_text). stdin_text is None when the prompt is
    passed as an argument instead.

    input_mode:
      - "stdin"  → prompt piped to stdin; argv = cmd as-is
      - "arg"    → prompt substituted for a "{prompt}" token in cmd, or
                   appended as the final argument if no token is present
    """
    cmd = list(spec.get("cmd", []))
    mode = spec.get("input_mode", "stdin")
    if mode == "arg":
        if "{prompt}" in cmd:
            argv = [full_prompt if tok == "{prompt}" else tok for tok in cmd]
        else:
            argv = cmd + [full_prompt]
        return argv, None
    # default: stdin
    return cmd, full_prompt


def _run_agent(
    agent_name: str,
    prompt: str,
    thread: str | None = None,
    project_dir: str | None = None,
    timeout_s: int | None = None,
) -> str:
    """Dispatch a prompt to a registered external agent and capture its
    response into the thread. Generic engine behind collab_ask and the
    per-agent convenience wrappers."""
    import subprocess
    import time

    key, spec = _resolve_agent(agent_name)
    if not key:
        available = ", ".join(_list_agent_names()) or "(none configured)"
        return (
            f"Unknown or disabled agent '{agent_name}'. "
            f"Available: {available}. Edit agents.json to add more."
        )

    display = spec.get("display_name", key.capitalize())
    cmd0 = (spec.get("cmd") or [None])[0]
    if not cmd0 or shutil.which(cmd0) is None:
        return f"Error: `{cmd0}` CLI for agent '{display}' not found on PATH."

    if not _read_thread(thread, project_dir):
        return _no_thread_msg(project_dir)

    if timeout_s is None:
        timeout_s = int(spec.get("timeout_s", 1800))

    thread_content = _read_thread(thread, project_dir)
    full_prompt = (
        "You are participating in a multi-agent collaboration. "
        "Here is the conversation thread so far:\n\n"
        f"---\n{thread_content}\n---\n\n"
        f"Now respond to this:\n{prompt}\n\n"
        "Be concise and direct. Reference other agents' ideas by name when relevant."
    )

    cwd = project_dir or os.getcwd()
    argv, stdin_text = _build_argv(spec, full_prompt)

    log_dir = _log_dir_for(key, project_dir)
    ts_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
    thread_tag = re.sub(r"[^a-zA-Z0-9_\-]", "_", thread or "THREAD")
    log_path = log_dir / f"{thread_tag}_{ts_tag}.log"
    err_path = log_dir / f"{thread_tag}_{ts_tag}.err"
    latest_path = log_dir / f"{thread_tag}_latest.log"

    try:
        with open(log_path, "w") as log_f, open(err_path, "w") as err_f:
            proc = subprocess.Popen(
                argv,
                stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
                stdout=log_f,
                stderr=err_f,
                text=True,
                cwd=cwd,
            )
            latest_path.write_text(str(log_path))

            if stdin_text is not None:
                assert proc.stdin is not None
                proc.stdin.write(stdin_text)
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

        stdout_text = log_path.read_text().strip() if log_path.exists() else ""
        stderr_text = err_path.read_text().strip() if err_path.exists() else ""

    except FileNotFoundError:
        return f"Error: `{cmd0}` CLI for agent '{display}' not found on PATH."

    rc = proc.returncode

    if timed_out:
        note = (
            f"**[{display} partial output — timed out after {timeout_s}s]**\n\n"
            f"Log: `{log_path}`\n\n"
            f"{stdout_text or '(no output captured before timeout)'}"
        )
        _append_to_thread(note, display, thread, project_dir)
        return (
            f"{display} timed out after {timeout_s}s. "
            f"Partial output ({len(stdout_text)} chars) appended to thread. "
            f"Log at {log_path}."
        )

    if rc != 0:
        note = (
            f"**[{display} exited with code {rc}]**\n\n"
            f"stderr:\n```\n{stderr_text[-2000:] if stderr_text else '(empty)'}\n```\n\n"
            f"stdout:\n{stdout_text or '(empty)'}"
        )
        _append_to_thread(note, display, thread, project_dir)
        return f"{display} exited with code {rc}. Output appended to thread. Log at {log_path}."

    response = stdout_text or f"(no output from {display})"
    _append_to_thread(response, display, thread, project_dir)
    return f"{display} responded and was captured in the thread:\n\n{response}"


def _check_agent(
    agent_name: str,
    thread: str | None = None,
    project_dir: str | None = None,
    tail_chars: int = 4000,
) -> str:
    """Read the most recent log for a given agent + thread."""
    key, spec = _resolve_agent(agent_name)
    if not key:
        return f"Unknown or disabled agent '{agent_name}'."
    display = spec.get("display_name", key.capitalize())

    log_dir = _collab_dir(project_dir) / f"_{key}_logs"
    thread_tag = re.sub(r"[^a-zA-Z0-9_\-]", "_", thread or "THREAD")
    latest_ptr = log_dir / f"{thread_tag}_latest.log"

    if not latest_ptr.exists():
        return f"No {display} runs found for this thread."

    log_path = Path(latest_ptr.read_text().strip())
    if not log_path.exists():
        return f"Log pointer exists but file missing: {log_path}"

    content = log_path.read_text()
    if len(content) > tail_chars:
        content = "…[truncated]…\n" + content[-tail_chars:]

    size_kb = log_path.stat().st_size / 1024
    mtime = datetime.fromtimestamp(log_path.stat().st_mtime).strftime("%H:%M:%S")

    return (
        f"Agent: {display}\n"
        f"Log: {log_path}\n"
        f"Size: {size_kb:.1f} KB | Last updated: {mtime}\n\n"
        f"--- content ---\n{content}"
    )


def _list_agent_names() -> list[str]:
    """Display names of all enabled agents."""
    return [
        spec.get("display_name", key)
        for key, spec in _load_registry().items()
        if spec.get("enabled", True)
    ]


# ── Generic agent tools ──────────────────────────────────────────────────────


@mcp.tool()
def collab_agents(project_dir: str | None = None) -> str:
    """List all external agents available for collab_ask, with their status.

    Args:
        project_dir: Project directory (defaults to cwd; unused but kept for
            signature symmetry).
    """
    agents = _load_registry()
    if not agents:
        return "No agents configured. Edit agents.json next to server.py."
    lines = []
    for key, spec in agents.items():
        display = spec.get("display_name", key)
        enabled = spec.get("enabled", True)
        cmd0 = (spec.get("cmd") or [None])[0]
        on_path = bool(cmd0) and shutil.which(cmd0) is not None
        aliases = ", ".join(spec.get("aliases", [])) or "—"
        status = "enabled" if enabled else "DISABLED"
        path_note = "on PATH" if on_path else f"⚠ `{cmd0}` NOT on PATH"
        lines.append(
            f"- **{display}** (`{key}`): {status}, {path_note} · aliases: {aliases}"
        )
    return "Registered collab agents:\n" + "\n".join(lines)


@mcp.tool()
def collab_ask(
    agent: str,
    prompt: str,
    thread: str | None = None,
    project_dir: str | None = None,
    timeout_s: int | None = None,
) -> str:
    """Send a prompt to any registered external agent and capture its
    response into the thread.

    The agent is given the full thread as context before your prompt.
    Streams output to a log file so partial output survives timeouts; on
    timeout or non-zero exit, whatever was captured is appended rather than
    discarded. Use collab_check to monitor progress, and collab_agents to
    see who is available.

    Args:
        agent: Agent name or alias (e.g. 'codex', 'antigravity', 'agy').
        prompt: The prompt to send.
        thread: Optional thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
        timeout_s: Max seconds to wait (default: the agent's configured value).
    """
    return _run_agent(agent, prompt, thread, project_dir, timeout_s)


@mcp.tool()
def collab_check(
    agent: str,
    thread: str | None = None,
    project_dir: str | None = None,
    tail_chars: int = 4000,
) -> str:
    """Check on a running or recently-finished invocation of any agent.

    Reads the current contents of that agent's most recent log for the
    given thread. Useful for a watchdog subagent that wants to monitor
    progress while collab_ask is still running.

    Args:
        agent: Agent name or alias (e.g. 'codex', 'antigravity').
        thread: Thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
        tail_chars: Return only the last N characters of the log.
    """
    return _check_agent(agent, thread, project_dir, tail_chars)


# ── Back-compat convenience wrappers ─────────────────────────────────────────


@mcp.tool()
def collab_ask_codex(
    prompt: str,
    thread: str | None = None,
    project_dir: str | None = None,
    timeout_s: int = 1800,
) -> str:
    """Send a prompt to Codex CLI and capture its response into the thread.

    Convenience wrapper for `collab_ask(agent='codex', ...)`. Requires the
    `codex` CLI on PATH. Use collab_check (agent='codex') to monitor.

    Args:
        prompt: The prompt to send to Codex.
        thread: Optional thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
        timeout_s: Max seconds to wait (default 1800 = 30 min).
    """
    return _run_agent("codex", prompt, thread, project_dir, timeout_s)


@mcp.tool()
def collab_check_codex(
    thread: str | None = None,
    project_dir: str | None = None,
    tail_chars: int = 4000,
) -> str:
    """Check on a running or recently-finished Codex invocation.

    Convenience wrapper for `collab_check(agent='codex', ...)`.

    Args:
        thread: Thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
        tail_chars: Return only the last N characters of the log.
    """
    return _check_agent("codex", thread, project_dir, tail_chars)


@mcp.tool()
def collab_ask_antigravity(
    prompt: str,
    thread: str | None = None,
    project_dir: str | None = None,
    timeout_s: int = 1800,
) -> str:
    """Send a prompt to Antigravity (Google) CLI and capture its response.

    Convenience wrapper for `collab_ask(agent='antigravity', ...)`. Requires
    the `agy` CLI on PATH. Use collab_check (agent='antigravity') to monitor.

    Args:
        prompt: The prompt to send to Antigravity.
        thread: Optional thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
        timeout_s: Max seconds to wait (default 1800 = 30 min).
    """
    return _run_agent("antigravity", prompt, thread, project_dir, timeout_s)


@mcp.tool()
def collab_check_antigravity(
    thread: str | None = None,
    project_dir: str | None = None,
    tail_chars: int = 4000,
) -> str:
    """Check on a running or recently-finished Antigravity invocation.

    Convenience wrapper for `collab_check(agent='antigravity', ...)`.

    Args:
        thread: Thread name (defaults to THREAD).
        project_dir: Project directory (defaults to cwd).
        tail_chars: Return only the last N characters of the log.
    """
    return _check_agent("antigravity", thread, project_dir, tail_chars)


if __name__ == "__main__":
    mcp.run()
