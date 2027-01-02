#!/usr/bin/env python3
"""A Codex statusline provider using newline-delimited MCP over stdio."""

import json
import sys
import os
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime


URI = "ui://cli-statusline/footer"
TOOL = {
    "name": "statusline",
    "title": "CLI Statusline (Claude / agy style)",
    "description": "Show model, directory, Git, context bar, session duration and token usage.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {
        "openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}
    },
}


# Match the bright ANSI palette used by the companion Antigravity script.
CYAN = "#55FFFF"
BLUE = "#5555FF"
MAGENTA = "#FF55FF"
WHITE = "#AAAAAA"
BRIGHT_WHITE = "#FFFFFF"
DIM = "#808080"
_GIT_WORKER = ThreadPoolExecutor(max_workers=1)
_BRANCH_CACHE = {}
_START_CACHE = {}


def fmt_tokens(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k" if n < 10_000 else f"{n / 1_000:.0f}k"
    return str(n)


def _read_branch(cwd, previous):
    try:
        result = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=2,
        )
        branch = result.stdout.strip() if result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        branch = previous
    return time.monotonic(), branch


def git_branch(cwd):
    """Only the MCP thread touches the cache. Never wait for Git on a read."""
    if not cwd:
        return ""
    updated, branch, pending = _BRANCH_CACHE.get(cwd, (None, "", None))
    if pending is not None:
        if not pending.done():
            return branch
        updated, branch = pending.result()
        pending = None
    if updated is None or time.monotonic() - updated >= 5:
        if len(_BRANCH_CACHE) >= 256 and cwd not in _BRANCH_CACHE:
            oldest = next(iter(_BRANCH_CACHE))
            _, _, evicted = _BRANCH_CACHE.pop(oldest)
            if evicted is not None:
                evicted.cancel()
        pending = _GIT_WORKER.submit(_read_branch, cwd, branch)
    _BRANCH_CACHE[cwd] = (updated, branch, pending)
    return branch


def session_clock(thread_id):
    # The MCP snapshot has no start time. Read only the matching local rollout's
    # first record, and never use another thread's timestamp as a fallback.
    if not isinstance(thread_id, str) or not re.fullmatch(
        r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", thread_id
    ):
        return ""
    now = time.monotonic()
    cached = _START_CACHE.get(thread_id)
    if cached is None or (cached[1] is None and now - cached[0] >= 60):
        start = None
        home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
        try:
            for path in (home / "sessions").glob(f"*/*/*/*{thread_id}.jsonl"):
                with path.open(encoding="utf-8") as stream:
                    record = json.loads(stream.readline(65536))
                stamp = record.get("payload", {}).get("timestamp") or record.get("timestamp")
                if stamp:
                    start = datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
                    break
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        if len(_START_CACHE) >= 256:
            _START_CACHE.clear()
        _START_CACHE[thread_id] = (now, start)
    start = _START_CACHE[thread_id][1]
    if start is None:
        return ""
    mins = max(0, int((time.time() - start) // 60))
    if mins < 1:
        return ""
    hrs, mins = divmod(mins, 60)
    return f"{hrs}hr {mins}m" if hrs else f"{mins}m"


def text(value, color=WHITE, bold=False):
    props = {"color": color}
    if bold:
        props["weight"] = "bold"
    return {"type": "text", "props": props, "children": [value]}


def context_bar(context):
    size = context.get("context_window_size") or 0
    used = context.get("used_tokens")
    pct = context.get("used_percentage")
    if pct is None and used is not None and size > 0:
        pct = used / size * 100
    if pct is None:
        return ""
    pct = max(0, min(100, pct))
    filled = round(pct / 100 * 16)
    if pct > 0:
        filled = max(1, filled)
    bar = "[" + "█" * filled + "░" * (16 - filled) + "]"
    # Do not invent a token count when the API only provides a percentage.
    if size > 0 and used is not None:
        return f"{bar} {fmt_tokens(used)}/{fmt_tokens(size)} ({pct:.0f}%)"
    return f"{bar} {pct:.0f}%"


def render(state):
    """Render only this displayed thread's snapshot, with optional local metadata."""
    thread = state.get("thread") or {}
    model = thread.get("model") or {}
    model_name = model.get("display_name") or model.get("id") or "Codex"
    reasoning = model.get("reasoning_level")
    if reasoning:
        model_name += f" ({reasoning})"
    segments = [text(model_name, CYAN)]
    cwd = (thread.get("workspace") or {}).get("cwd") or ""
    if cwd:
        children = [text(cwd, BLUE)]
        branch = git_branch(cwd)
        if branch:
            children += [" ", text(f"({branch})", MAGENTA)]
        segments.append({"type": "text", "children": children})
    usage = thread.get("usage") or {}
    bar = context_bar(usage.get("context") or {})
    if bar:
        segments.append(text(bar, BRIGHT_WHITE, bold=True))
    clock = session_clock(thread.get("id"))
    if clock:
        segments.append(text(clock))
    counts = usage.get("total") or {}
    output = counts.get("output_tokens") or 0
    total = (counts.get("total_input_tokens") or 0) + output
    parts = []
    if total > 0:
        parts.append(f"Total: {fmt_tokens(total)}")
    if output > 0:
        parts.append(f"Out: {fmt_tokens(output)}")
    if parts:
        segments.append(text(" ".join(parts)))
    children = []
    for segment in segments:
        if children:
            children.append(text(" | ", DIM))
        children.append(segment)
    return {"type": "text", "props": {"preserveWhitespace": True}, "children": children}


def respond(method, params):
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "cli-statusline", "version": "1.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            raise ValueError("Unknown tool name")
        return {
            "content": [{"type": "text", "text": f"The statusline resource is {URI}."}]
        }
    if method == "resources/list":
        return {
            "resources": [
                {"name": "footer", "uri": URI, "mimeType": "application/json"}
            ]
        }
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read":
        if params.get("uri") != URI:
            raise ValueError("Unknown resource URI")
        state = params.get("_meta", {}).get("com.openai/codex-statusline-state", {})
        return {
            "contents": [
                {
                    "uri": URI,
                    "mimeType": "application/json",
                    "text": json.dumps(render(state), ensure_ascii=False),
                }
            ]
        }
    raise KeyError(method)


def main():
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or not isinstance(
                request.get("method"), str
            ):
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in request:
                continue
            else:
                reply["id"] = request["id"]
                reply["result"] = respond(request["method"], request.get("params", {}))
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except (TypeError, ValueError, AttributeError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
