"""PreToolUse hook: a human approves every post, and the queue is never edited by hand.

Claude Code runs this before Bash, Edit, Write, MultiEdit and NotebookEdit calls, with the call as JSON on
stdin. It returns permission decisions
(https://code.claude.com/docs/en/hooks.md#pretooluse-decision-control):

* a Bash command that calls ``social_cli ... approve`` or ``social_cli ... mark-posted`` -> "ask", so a human
  confirms the approval, or that "I posted it". The match is broad (any command mentioning "social_cli" and
  the word), and it still asks when the post id cannot be read or is not in the queue.
* a Bash command that mentions ``queue.json`` -> "ask" (the CLI never needs to name the file).
* an Edit/Write/MultiEdit/NotebookEdit of ``<content_dir>/queue.json`` -> "deny".
* anything else -> allow (no output).
* a failure inside this hook -> "deny" (fail closed: publishing cannot be undone).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# This file is run directly as ``python3 <plugin>/scripts/social/guard.py``, so its directory is on
# sys.path, not the ``scripts/`` parent that holds the package. Add that parent so ``import social`` works.
_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from social import queue_store  # noqa: E402

_FILE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
_APPROVE_WORD = re.compile(r"\bapprove\b", re.IGNORECASE)
_MARK_WORD = re.compile(r"\bmark-posted\b", re.IGNORECASE)
_ID_RE = re.compile(r"[A-Za-z0-9_-]+")


def _hook(decision: str, reason: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }


def _ask(reason: str) -> dict:
    return _hook("ask", reason)


def _deny(reason: str) -> dict:
    return _hook("deny", reason)


def _token_after(command: str, word: str) -> str:
    """The token after ``word`` when it looks like a post id, else ''."""
    match = re.search(rf"\b{word}\b\s+(\S+)", command, re.IGNORECASE)
    if not match:
        return ""
    candidate = match.group(1).strip("\"'")
    return candidate if _ID_RE.fullmatch(candidate) else ""


def _details(post) -> str:
    when = post.scheduled_at or "not scheduled"
    caption = " ".join(post.caption.split())
    if len(caption) > 200:
        caption = caption[:197] + "..."
    return f'post {post.id} ({post.kind}) - caption: "{caption}" - scheduled for {when}'


def _ask_approve(command: str, project: Path) -> dict:
    post_id = _token_after(command, "approve")
    if not post_id:
        return _ask("A post approval is being requested, but the post id could not be read. "
                    "A human must confirm this approval.")
    try:
        queue = queue_store.load(queue_store.queue_path(project))
    except Exception:  # noqa: BLE001 - details missing, but an approval still needs a human
        return _ask(f"Approve post {post_id}? The queue could not be read to show its details. "
                    "A human must confirm this approval.")
    post = next((p for p in queue.posts if p.id == post_id), None)
    if post is None:
        return _ask(f"Approve post {post_id}? (unknown post - not found in the queue.) "
                    "A human must confirm this approval.")
    return _ask(f"Approve {_details(post)}. A human must confirm this.")


def _ask_mark_posted(command: str, project: Path) -> dict:
    post_id = _token_after(command, "mark-posted")
    if not post_id:
        return _ask("A post is being marked published, but the post id could not be read. "
                    "Confirm that you posted it by hand.")
    try:
        queue = queue_store.load(queue_store.queue_path(project))
    except Exception:  # noqa: BLE001 - details missing, but marking posted still needs a human
        return _ask(f"Mark post {post_id} as published? The queue could not be read to show its details. "
                    "Confirm that you posted it by hand.")
    post = next((p for p in queue.posts if p.id == post_id), None)
    if post is None:
        return _ask(f"Mark post {post_id} as published? (unknown post - not found in the queue.) "
                    "Confirm that you posted it by hand.")
    return _ask(f"Mark {_details(post)} as published - did you post it by hand? A human must confirm this.")


def _decide_bash(command: str, project: Path) -> dict | None:
    if not command:
        return None
    lowered = command.lower()
    has_cli = "social_cli" in lowered
    if has_cli and _APPROVE_WORD.search(command):
        return _ask_approve(command, project)
    if has_cli and _MARK_WORD.search(command):
        return _ask_mark_posted(command, project)
    if "queue.json" in lowered:
        return _ask("This command changes the queue file directly. Change the queue through social_cli.py "
                    "(for example `social_cli.py approve <id>`), not by editing queue.json.")
    return None


def _decide_file_edit(call: dict, project: Path) -> dict | None:
    tool_input = call.get("tool_input") or {}
    path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if not path:
        return None
    try:
        target = Path(path).resolve()
        queue_file = (queue_store.content_dir(project) / "queue.json").resolve()
    except OSError:
        return _deny("could not check whether this edit touches queue.json; refusing to be safe.")
    if target == queue_file:
        return _deny("queue.json is changed only through social_cli.py (for example `social_cli.py approve <id>`), "
                     "never by editing the file directly.")
    return None


def decide(call: dict, *, cwd: str | Path | None = None) -> dict | None:
    """The decision for one tool call: ``None`` to allow, else the hook output to print."""
    call = call or {}
    tool = call.get("tool_name")
    project = Path(call.get("cwd") or cwd or Path.cwd())
    if tool == "Bash":
        return _decide_bash((call.get("tool_input") or {}).get("command", ""), project)
    if tool in _FILE_TOOLS:
        return _decide_file_edit(call, project)
    return None


def main() -> int:
    """Read the call from stdin and print the decision (or nothing to allow)."""
    try:
        decision = decide(json.load(sys.stdin))
    except Exception as exc:  # noqa: BLE001 - fail closed on any error
        decision = _deny(f"the approval guard failed: {exc}; ask the user to approve manually with "
                         "`! python3 .../social_cli.py approve <id>`")
    if decision is not None:
        print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
