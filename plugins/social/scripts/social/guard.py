"""PreToolUse hook: only a human may approve a post, so ``social_cli.py approve`` asks, and any failure denies.

Claude Code runs this before every Bash call, with the call as JSON on stdin. For a command that runs
``social_cli.py approve <id>`` it returns the permission decision ``"ask"``
(https://code.claude.com/docs/en/hooks.md#pretooluse-decision-control), so the user sees the post's
caption and time and confirms. Anything else passes (allow). Unlike the odux hook, this one fails closed:
if it cannot confirm the post it denies, because publishing cannot be undone.
"""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path

# This file is run directly as ``python3 <plugin>/scripts/social/guard.py``, so its directory is on
# sys.path, not the ``scripts/`` parent that holds the package. Add that parent so ``import social`` works.
_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from social import queue_store  # noqa: E402


def _deny(reason: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def _ask(reason: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }


def approve_id(command: str) -> str | None:
    """The post id a ``social_cli.py approve <id>`` command targets, or None when it isn't one."""
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    for i, word in enumerate(words):
        if word.endswith("social_cli.py"):
            rest = words[i + 1 :]
            if len(rest) >= 2 and rest[0] == "approve":
                return rest[1]
            return None
    return None


def decide(call: dict, *, cwd: str | Path | None = None) -> dict | None:
    """The decision for one Bash call: ``None`` to allow, else the hook output to print."""
    if (call or {}).get("tool_name") != "Bash":
        return None
    command = (call.get("tool_input") or {}).get("command", "")
    post_id = approve_id(command)
    if post_id is None:
        return None

    project = Path(call.get("cwd") or cwd or Path.cwd())
    try:
        queue = queue_store.load(queue_store.queue_path(project))
    except Exception as exc:  # noqa: BLE001 - fail closed: a broken queue must not allow approval
        return _deny(f"cannot read the queue to confirm the approval: {exc}")
    post = next((p for p in queue.posts if p.id == post_id), None)
    if post is None:
        return _deny(f"no post with id {post_id}; run `social_cli.py list` to see the ids")

    when = post.scheduled_at or "not scheduled"
    caption = " ".join(post.caption.split())
    if len(caption) > 200:
        caption = caption[:197] + "..."
    return _ask(f'Approve post {post.id} ({post.kind})? Caption: "{caption}" · scheduled for {when}. '
                "A human must confirm this.")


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
