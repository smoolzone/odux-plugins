"""The approval guard: approve asks (broadly), direct queue edits are blocked, and failures deny."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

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


@pytest.mark.parametrize(
    "command",
    [
        'bash -c "python3 social_cli.py approve abcd1234"',
        "S=social_cli.py; python3 $S approve abcd1234",
        "python3 -m social_cli approve abcd1234",
        "python3 /abs/scripts/social_cli.py approve abcd1234",
    ],
)
def test_any_way_of_running_approve_asks(guard, tmp_path: Path, command: str) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    assert _decision(guard(command))["permissionDecision"] == "ask"


def test_approve_without_a_readable_id_still_asks(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    assert _decision(guard("python3 social_cli.py approve"))["permissionDecision"] == "ask"


def test_other_commands_are_allowed(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    for command in ("social_cli.py list", "social_cli.py add --caption hi", "social_cli.py show abcd1234", "cat file.txt"):
        done = guard(command)
        assert done.stdout == "" and done.returncode == 0, command


def test_approving_an_unknown_id_still_asks(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    decision = _decision(guard("social_cli.py approve nope"))
    assert decision["permissionDecision"] == "ask"
    assert "unknown post" in decision["permissionDecisionReason"]


def test_an_unreadable_queue_still_asks(guard, tmp_path: Path) -> None:
    (tmp_path / "queue.json").write_text(json.dumps({"version": 2, "posts": []}), encoding="utf-8")
    assert _decision(guard("social_cli.py approve abcd1234"))["permissionDecision"] == "ask"


def test_a_bash_command_that_touches_queue_json_asks(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    for command in (
        "echo '{}' > social/queue.json",
        "sed -i '' 's/draft/approved/' social/queue.json",
        "cat social/queue.json",
    ):
        assert _decision(guard(command))["permissionDecision"] == "ask", command


@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit", "NotebookEdit"])
def test_editing_the_queue_file_is_denied(guard, tmp_path: Path, tool: str) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    call = json.dumps(
        {"tool_name": tool, "tool_input": {"file_path": str(tmp_path / "queue.json")}, "cwd": str(tmp_path)}
    )
    assert _decision(guard(raw=call))["permissionDecision"] == "deny"


def test_editing_another_file_is_allowed(guard, tmp_path: Path) -> None:
    call = json.dumps(
        {"tool_name": "Write", "tool_input": {"file_path": str(tmp_path / "brand.md")}, "cwd": str(tmp_path)}
    )
    assert guard(raw=call).stdout == ""


def test_a_crashed_guard_denies(guard, tmp_path: Path) -> None:
    done = guard(raw="this is not JSON")
    decision = _decision(done)
    assert decision["permissionDecision"] == "deny"
    assert "guard failed" in decision["permissionDecisionReason"]


def test_the_hook_watches_bash_and_the_edit_tools_and_blocks_on_failure() -> None:
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    entry = hooks["hooks"]["PreToolUse"][0]
    for tool in ("Bash", "Edit", "Write", "MultiEdit", "NotebookEdit"):
        assert tool in entry["matcher"]
    (hook,) = entry["hooks"]
    assert hook["onFailure"] == "block"
    assert "guard.py" in hook["command"]


def test_mark_posted_asks(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    decision = _decision(guard("python3 social_cli.py mark-posted abcd1234"))
    assert decision["permissionDecision"] == "ask"
    assert "abcd1234" in decision["permissionDecisionReason"]
    assert "post it by hand" in decision["permissionDecisionReason"]


@pytest.mark.parametrize(
    "command",
    [
        'bash -c "python3 social_cli.py mark-posted abcd1234"',
        "S=social_cli.py; python3 $S mark-posted abcd1234",
        "python3 -m social_cli mark-posted abcd1234",
    ],
)
def test_any_way_of_running_mark_posted_asks(guard, tmp_path: Path, command: str) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    assert _decision(guard(command))["permissionDecision"] == "ask"


def test_mark_posted_with_an_unknown_id_still_asks(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    assert _decision(guard("social_cli.py mark-posted nope"))["permissionDecision"] == "ask"


def test_a_queue_json_command_is_asked_even_if_it_mentions_social_cli(guard, tmp_path: Path) -> None:
    write_queue(tmp_path / "queue.json", [A_POST])
    decision = _decision(guard("sed -i '' 's/draft/approved/' social/queue.json # social_cli"))
    assert decision["permissionDecision"] == "ask"
