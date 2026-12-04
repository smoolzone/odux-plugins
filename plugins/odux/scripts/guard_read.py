"""PreToolUse hook (HS7.3): a whole read of a big file is turned into a question for the cheaper reading model.

Claude Code runs this before every Read and Bash call, with the call as JSON on stdin. It denies, with the exact
command to run instead, only:

* a Read of a text file longer than ``min_lines`` with neither ``offset`` nor ``limit`` (a targeted read passes:
  Claude reads exactly what it edits);
* a plain ``cat``/``less``/``more`` of such a file, or ``head``/``tail`` asking for more lines than ``min_lines``
  (anything piped, chained or redirected passes: that is already a targeted read).

Everything else passes untouched, and so does every call when delegation is off (no reading model set) or anything
here goes wrong: this hook may save money, it must never stop the agent working. Standard library only.
"""

from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path

BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".ipynb", ".zip", ".gz", ".ico", ".svg"}
SHELL_JOINS = ("|", ";", "&", ">", "<", "$(", "`")
COUNT_CAP = 200_000  # lines counted at most; a file past this is reported as "over 200,000 lines"


# Where an option can also come from when it is not set in the plug-in's settings: scripted runs (CI, ODUX's job
# harness) set these instead of answering /plugin configure.
ENV_FALLBACK = {"worker_model": "ODUX_READ_MODEL", "gateway_url": "ODUX_GATEWAY_URL", "min_lines": "ODUX_MIN_LINES"}


def _option(name: str, default: str = "") -> str:
    """The plug-in setting ``name``; when it is not set, its ``ODUX_*`` environment variable; else ``default``."""
    value = os.environ.get(f"CLAUDE_PLUGIN_OPTION_{name.upper()}", "").strip()
    return value or os.environ.get(ENV_FALLBACK.get(name, ""), "").strip() or default


def line_count(path: Path, stop_after: int) -> int:
    """Lines in a text file, counted no further than ``stop_after + 1``; 0 for anything that is not a text file."""
    try:
        if path.suffix.lower() in BINARY_SUFFIXES or not path.is_file():
            return 0
        n = 0
        with path.open("rb") as f:
            head = f.read(8192)
            if b"\0" in head:
                return 0
            n = head.count(b"\n")
            for chunk in iter(lambda: f.read(1 << 16), b""):
                n += chunk.count(b"\n")
                if n > stop_after:
                    break
        return n
    except OSError:
        return 0


def _big_files_in_bash(command: str, cwd: Path, min_lines: int) -> list[tuple[str, int]]:
    if any(j in command for j in SHELL_JOINS):
        return []
    try:
        words = shlex.split(command)
    except ValueError:
        return []
    if not words or words[0] not in ("cat", "less", "more", "head", "tail"):
        return []
    if words[0] in ("head", "tail"):
        wanted = 10
        for i, w in enumerate(words):
            if w == "-n" and i + 1 < len(words) and words[i + 1].lstrip("+-").isdigit():
                wanted = int(words[i + 1].lstrip("+-"))
            elif w.startswith("-n") and w[2:].lstrip("+-").isdigit():
                wanted = int(w[2:].lstrip("+-"))
            elif w.startswith("-") and w[1:].isdigit():
                wanted = int(w[1:])
        if wanted <= min_lines:
            return []
    found = []
    for w in words[1:]:
        if w.startswith("-") or w.isdigit():
            continue
        n = line_count(cwd / w, COUNT_CAP)
        if n > min_lines:
            found.append((w, n))
    return found


def decide(call: dict, *, worker: str, gateway: str, min_lines: int) -> str | None:
    """The reason to deny ``call`` (shown to Claude), or None to let it run."""
    if not worker:
        return None
    tool, args = call.get("tool_name"), call.get("tool_input") or {}
    cwd = Path(str(call.get("cwd") or "."))
    if tool == "Read":
        if args.get("offset") is not None or args.get("limit") is not None:
            return None
        path = str(args.get("file_path") or "")
        n = line_count(cwd / path, COUNT_CAP)
        big = [(path, n)] if n > min_lines else []
    elif tool == "Bash":
        big = _big_files_in_bash(str(args.get("command") or ""), cwd, min_lines)
    else:
        return None
    if not big:
        return None
    run = str(call.get("session_id") or "")
    paths = " ".join(shlex.quote(p) for p, _ in big)
    sizes = ", ".join(f"{p} is {n:,} lines" if n <= COUNT_CAP else f"{p} is over {COUNT_CAP:,} lines" for p, n in big)
    script = (
        Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parent.parent)
        / "scripts"
        / "odux_read.py"
    )
    command = (
        f"python3 {shlex.quote(str(script))} --gateway {shlex.quote(gateway)} --model {shlex.quote(worker)}"
        + (f" --run {shlex.quote(run)}" if run else "")
        + f' --question "<what you need to know>" --paths {paths}'
    )
    return (
        f"Not read whole: {sizes} (over {min_lines:,}). A cheaper model reads it for you and answers with names and "
        f"line numbers. Ask it with Bash:\n  {command}\n"
        "Ask about several files in one call. To edit, read just the lines you need with Read's offset and limit."
    )


def main() -> int:
    try:
        call = json.load(sys.stdin)
        try:
            min_lines = int(float(_option("min_lines", "350")))
        except ValueError:
            min_lines = 350
        reason = decide(
            call,
            worker=_option("worker_model"),
            gateway=_option("gateway_url", "http://127.0.0.1:8787/v1"),
            min_lines=max(min_lines, 1),
        )
    except Exception:  # noqa: BLE001 - never stop the agent because the hook failed
        return 0
    if reason:
        out = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
