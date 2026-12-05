"""The approval guard: approve asks, everything else allows, and any failure denies."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import PLUGIN, write_queue

A_POST = {
    "id": "abcd1234",
    "kind": "image",
    "caption": "Hello world, this is a caption",
    "scheduled_at": "2026-12-10T09:00:00+00:00",
    "status": "draft",
}


def _decision(guard) -> dict:
    out = json.loads(guard.stdout)
    return out["hookSpecificOutput"]


def test_approve_asks_with_the_caption_and_time(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    done = guard("python3 social_cli.py approve abcd1234")
    decision = _decision(done)
    assert decision["permissionDecision"] == "ask"
    assert "abcd1234" in decision["permissionDecisionReason"]
    assert "Hello world" in decision["permissionDecisionReason"]
    assert "2026-12-10" in decision["permissionDecisionReason"]


def test_approve_via_an_absolute_script_path_also_asks(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    done = guard(f"python3 /path/to/scripts/social_cli.py approve abcd1234")
    assert _decision(done)["permissionDecision"] == "ask"


def test_other_commands_are_allowed(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    for command in ("social_cli.py list", "social_cli.py add --caption hi", "social_cli.py show abcd1234", "cat file.txt"):
        done = guard(command)
        assert done.stdout == "" and done.returncode == 0, command


def test_approving_an_unknown_id_denies(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    decision = _decision(guard("social_cli.py approve nope"))
    assert decision["permissionDecision"] == "deny"
    assert "no post with id nope" in decision["permissionDecisionReason"]


def test_an_unreadable_queue_denies(guard, tmp_path: Path) -> None:
    (tmp_path / "queue.json").write_text(json.dumps({"version": 2, "posts": []}), encoding="utf-8")
    decision = _decision(guard("social_cli.py approve abcd1234"))
    assert decision["permissionDecision"] == "deny"


def test_a_crashed_guard_denies(guard, tmp_path: Path) -> None:
    done = guard(raw="this is not JSON")
    decision = _decision(done)
    assert decision["permissionDecision"] == "deny"
    assert "guard failed" in decision["permissionDecisionReason"]


def test_the_hook_blocks_bash_on_failure() -> None:
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    bash_hooks = hooks["hooks"]["PreToolUse"][0]
    assert bash_hooks["matcher"] == "Bash"
    (hook,) = bash_hooks["hooks"]
    assert hook["onFailure"] == "block"
    assert "guard.py" in hook["command"]
