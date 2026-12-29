#!/usr/bin/env python3
from datetime import datetime, timezone
import json
import os
import subprocess
import sys

RESET = "\033[0m"
BRIGHT_CYAN = "\033[96m"
BRIGHT_BLUE = "\033[94m"
BRIGHT_MAGENTA = "\033[95m"
BOLD_BRIGHT_WHITE = "\033[1;97m"
WHITE = "\033[37m"
DIM = "\033[90m"


def fmt_tokens(n):
    if not n:
        return "0"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k" if n < 10_000 else f"{n / 1_000:.0f}k"
    return str(n)


def get_git_branch(cwd):
    if not cwd or not os.path.isdir(cwd):
        return ""
    try:
        res = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=0.3,
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return ""


def get_session_clock(transcript_path):
    if not transcript_path or not os.path.isfile(transcript_path):
        return ""
    try:
        with open(transcript_path, "r", encoding="utf-8", errors="ignore") as f:
            first_line = f.readline()
        if not first_line:
            return ""
        rec = json.loads(first_line)
        created = rec.get("created_at")
        if not created:
            return ""
        start = datetime.fromisoformat(created.replace("Z", "+00:00"))
        elapsed = int((datetime.now(timezone.utc) - start).total_seconds())
        if elapsed < 60:
            return ""
        mins = elapsed // 60
        hrs, rem_mins = divmod(mins, 60)
        if hrs > 0:
            return f"{hrs}hr {rem_mins}m"
        return f"{rem_mins}m"
    except Exception:
        return ""


def build_context_bar(used_tokens, win_size, used_pct):
    width = 16
    if win_size > 0:
        pct = (used_tokens / win_size * 100.0) if used_tokens > 0 else (used_pct or 0.0)
    else:
        pct = used_pct or 0.0
    pct_clamped = max(0.0, min(100.0, pct))
    filled = int(round(pct_clamped / 100.0 * width))
    if pct_clamped > 0 and filled == 0:
        filled = 1
    bar = "█" * filled + "░" * (width - filled)
    if win_size > 0:
        return f"[{bar}] {fmt_tokens(used_tokens)}/{fmt_tokens(win_size)} ({pct_clamped:.0f}%)"
    return f"[{bar}] {pct_clamped:.0f}%"


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return

    sep = f" {DIM}|{RESET} "
    segments = []

    # 1. Model (brightCyan)
    model = data.get("model") or {}
    model_name = model.get("display_name") or model.get("id") or ""
    if model_name:
        segments.append(f"{BRIGHT_CYAN}{model_name}{RESET}")

    # 2. CWD (brightBlue) + optional git branch (brightMagenta)
    ws = data.get("workspace") or {}
    cwd = ws.get("current_dir") or data.get("cwd") or ""
    if cwd:
        branch = get_git_branch(cwd)
        dir_part = f"{BRIGHT_BLUE}{cwd}{RESET}"
        if branch:
            dir_part += f" {BRIGHT_MAGENTA}({branch}){RESET}"
        segments.append(dir_part)

    # 3. Context bar (bold brightWhite)
    ctx = data.get("context_window") or {}
    win_size = ctx.get("context_window_size") or 0
    used_pct = ctx.get("used_percentage")
    cur = ctx.get("current_usage") or {}
    cur_tokens = (
        (cur.get("input_tokens") or 0)
        + (cur.get("cache_creation_input_tokens") or 0)
        + (cur.get("cache_read_input_tokens") or 0)
    )
    if win_size > 0 or used_pct is not None:
        bar_str = build_context_bar(cur_tokens, win_size, used_pct)
        segments.append(f"{BOLD_BRIGHT_WHITE}{bar_str}{RESET}")

    # 4. Session clock (white, hide if 0)
    clock = get_session_clock(data.get("transcript_path"))
    if clock:
        segments.append(f"{WHITE}{clock}{RESET}")

    # 5. Total & Output tokens (white, hide if 0)
    total_in = ctx.get("total_input_tokens") or 0
    total_out = ctx.get("total_output_tokens") or 0
    total_all = total_in + total_out
    token_parts = []
    if total_all > 0:
        token_parts.append(f"Total: {fmt_tokens(total_all)}")
    if total_out > 0:
        token_parts.append(f"Out: {fmt_tokens(total_out)}")
    if token_parts:
        segments.append(f"{WHITE}{' '.join(token_parts)}{RESET}")

    if segments:
        print(sep.join(segments))


if __name__ == "__main__":
    main()
