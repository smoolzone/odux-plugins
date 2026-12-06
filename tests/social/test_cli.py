"""The CLI, tested from the outside: init, add, list, show, approve and unapprove."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from conftest import SCRIPTS


def test_init_creates_the_content_folder(cli, tmp_path: Path) -> None:
    done = cli("init")
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "brand.md").exists()
    assert (tmp_path / "media").is_dir()
    queue = json.loads((tmp_path / "queue.json").read_text(encoding="utf-8"))
    assert queue == {"version": 1, "posts": []}


def test_init_is_idempotent_and_keeps_an_existing_brand(cli, tmp_path: Path) -> None:
    (tmp_path / "brand.md").write_text("custom voice", encoding="utf-8")
    assert cli("init").returncode == 0
    assert (tmp_path / "brand.md").read_text(encoding="utf-8") == "custom voice"


def test_add_then_list_then_show(cli, tmp_path: Path) -> None:
    assert cli("init").returncode == 0
    added = cli("add", "--kind", "image", "--caption", "Hello world", "--media", "media/p.jpg")
    assert added.returncode == 0, added.stderr
    post_id = added.stdout.split()[2]  # "added post <id> (image) as draft"

    listed = cli("list")
    assert post_id in listed.stdout and "draft" in listed.stdout and "Hello world" in listed.stdout

    shown = cli("show", post_id)
    data = json.loads(shown.stdout)
    assert data["id"] == post_id and data["status"] == "draft" and data["media"] == ["media/p.jpg"]


def test_approve_moves_draft_to_approved_and_records_a_human(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    assert cli("approve", post_id).returncode == 0
    data = json.loads(cli("show", post_id).stdout)
    assert data["status"] == "approved"
    assert data["history"] == [{"at": data["history"][0]["at"], "status": "approved", "by": "human"}]


def test_approving_an_approved_post_fails(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    assert cli("approve", post_id).returncode == 0
    again = cli("approve", post_id)
    assert again.returncode == 2 and "cannot move from approved to approved" in again.stderr


def test_unapprove_sends_an_approved_post_back_to_draft(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    cli("approve", post_id)
    assert cli("unapprove", post_id).returncode == 0
    assert json.loads(cli("show", post_id).stdout)["status"] == "draft"


def test_approve_unknown_id_fails(cli, tmp_path: Path) -> None:
    cli("init")
    done = cli("approve", "nope")
    assert done.returncode == 2 and "no post with id nope" in done.stderr


def test_add_with_a_bad_scheduled_at_fails(cli, tmp_path: Path) -> None:
    cli("init")
    done = cli("add", "--caption", "hi", "--scheduled-at", "tomorrow")
    assert done.returncode == 2 and "scheduled-at" in done.stderr


def test_list_of_an_empty_queue_says_so(cli, tmp_path: Path) -> None:
    cli("init")
    assert "no posts yet" in cli("list").stdout


def test_the_scripts_use_the_standard_library_only() -> None:
    # Users run them with whatever python3 their machine has, with nothing installed.
    allowed = {
        "__future__", "argparse", "json", "os", "re", "shlex", "sys", "secrets", "datetime", "enum",
        "dataclasses", "pathlib", "typing", "tempfile", "hashlib", "platform", "subprocess", "time",
        "urllib", "social",
    }
    for script in SCRIPTS.glob("*.py"):
        _assert_imports(script, allowed)
    for script in (SCRIPTS / "social").glob("*.py"):
        _assert_imports(script, allowed)
    for script in (SCRIPTS / "social" / "adapters").glob("*.py"):
        _assert_imports(script, allowed)


def _assert_imports(script: Path, allowed: set[str]) -> None:
    for node in ast.walk(ast.parse(script.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names = {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names = {(node.module or "").split(".")[0]}
        else:
            continue
        assert names <= allowed, f"{script.name} imports {names - allowed}"


def test_changing_content_after_approval_voids_it(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "First caption").stdout.split()[2]
    assert cli("approve", post_id).returncode == 0
    queue_path = tmp_path / "queue.json"
    data = json.loads(queue_path.read_text(encoding="utf-8"))
    data["posts"][0]["caption"] = "Edited after approval"  # keep the old approved_hash
    queue_path.write_text(json.dumps(data), encoding="utf-8")
    assert "approval void, content changed" in cli("list").stdout
    assert "approval void, content changed" in cli("show", post_id).stderr


def test_handoff_requires_an_approved_post(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    done = cli("handoff", post_id, "--dry-run")
    assert done.returncode == 2 and "not approved" in done.stderr


def test_handoff_on_an_approved_post_prints_the_steps(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "Hello world").stdout.split()[2]
    assert cli("approve", post_id).returncode == 0
    done = cli("handoff", post_id, "--dry-run")
    assert done.returncode == 0, done.stderr
    assert "Next steps:" in done.stdout
    assert "instagram.com" in done.stdout
    assert "Hello world" in done.stdout  # a dry run prints the caption
    assert f"mark-posted {post_id}" in done.stdout


def test_handoff_refuses_when_the_approval_is_void(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "First").stdout.split()[2]
    cli("approve", post_id)
    queue_path = tmp_path / "queue.json"
    data = json.loads(queue_path.read_text(encoding="utf-8"))
    data["posts"][0]["caption"] = "Changed"  # keep the old approved_hash
    queue_path.write_text(json.dumps(data), encoding="utf-8")
    done = cli("handoff", post_id, "--dry-run")
    assert done.returncode == 2 and "approval void" in done.stderr


def test_mark_posted_records_a_published_post_with_its_url(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    cli("approve", post_id)
    done = cli("mark-posted", post_id, "--url", "https://instagram.com/p/xyz")
    assert done.returncode == 0, done.stderr
    data = json.loads(cli("show", post_id).stdout)
    assert data["status"] == "published"
    assert data["remote_id"] == "https://instagram.com/p/xyz"
    assert [h["status"] for h in data["history"]] == ["approved", "publishing", "published"]


def test_mark_posted_requires_an_approved_post(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    done = cli("mark-posted", post_id)
    assert done.returncode == 2 and "not approved" in done.stderr


def test_mark_posted_twice_fails(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    cli("approve", post_id)
    assert cli("mark-posted", post_id).returncode == 0
    assert cli("mark-posted", post_id).returncode == 2


def test_handoff_records_the_time_and_list_shows_it(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    cli("approve", post_id)
    # A real handoff (not --dry-run) with SOCIAL_NO_OPEN set touches nothing but still records the time.
    assert cli("handoff", post_id).returncode == 0
    data = json.loads((tmp_path / "queue.json").read_text(encoding="utf-8"))
    assert data["posts"][0]["handed_off_at"]  # recorded
    assert "handed off, waiting for mark-posted" in cli("list").stdout


def test_unapprove_clears_the_handoff(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    cli("approve", post_id)
    assert cli("handoff", post_id).returncode == 0
    assert cli("unapprove", post_id).returncode == 0
    data = json.loads((tmp_path / "queue.json").read_text(encoding="utf-8"))
    assert data["posts"][0]["handed_off_at"] == ""


def test_publish_due_needs_a_token(cli, tmp_path: Path) -> None:
    cli("init")
    done = cli("publish-due")
    assert done.returncode == 2 and "IG_ACCESS_TOKEN" in done.stderr


def test_publish_due_needs_an_ig_user_id(cli, tmp_path: Path) -> None:
    cli("init")
    done = cli("publish-due", extra_env={"IG_ACCESS_TOKEN": "x"})
    assert done.returncode == 2 and "ig_user_id" in done.stderr


def test_publish_due_dry_run_needs_no_token_and_lists_the_plan(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    cli("approve", post_id)
    done = cli("publish-due", "--dry-run")  # no IG_ACCESS_TOKEN set
    assert done.returncode == 0, done.stderr
    assert f"would publish post {post_id}" in done.stdout


def test_publish_due_dry_run_skips_a_handed_off_post(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    cli("approve", post_id)
    cli("handoff", post_id)  # records handed_off_at, so the API must not publish it
    done = cli("publish-due", "--dry-run")
    assert post_id not in done.stdout
    assert "nothing is due" in done.stdout


def test_show_notes_a_published_post_with_no_media_id(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    cli("approve", post_id)
    assert cli("mark-posted", post_id).returncode == 0  # no --url, so remote_id stays empty
    assert "media id is unknown" in cli("show", post_id).stderr


def test_report_needs_a_token(cli, tmp_path: Path) -> None:
    cli("init")
    done = cli("report")
    assert done.returncode == 2 and "IG_ACCESS_TOKEN" in done.stderr


def test_report_needs_an_ig_user_id(cli, tmp_path: Path) -> None:
    cli("init")
    done = cli("report", extra_env={"IG_ACCESS_TOKEN": "x"})
    assert done.returncode == 2 and "ig_user_id" in done.stderr

def test_approve_without_a_human_confirmation_fails_closed(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    # No --yes, no SOCIAL_NO_CONFIRM and stdin is not a TTY: the CLI must refuse rather than approve.
    done = cli("approve", post_id, extra_env={"SOCIAL_NO_CONFIRM": "", "CLAUDE_PLUGIN_ROOT": ""})
    assert done.returncode == 2 and "must confirm" in done.stderr
    assert json.loads(cli("show", post_id).stdout)["status"] == "draft"


def test_approve_with_yes_needs_no_prompt(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    done = cli("approve", post_id, "--yes", extra_env={"SOCIAL_NO_CONFIRM": "", "CLAUDE_PLUGIN_ROOT": ""})
    assert done.returncode == 0, done.stderr
    assert json.loads(cli("show", post_id).stdout)["status"] == "approved"


def test_approve_under_claude_skips_the_prompt(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    # Under Claude Code the guard hook has already asked the human, so the CLI does not ask again.
    done = cli("approve", post_id, extra_env={"SOCIAL_NO_CONFIRM": "", "CLAUDE_PLUGIN_ROOT": "/plugin"})
    assert done.returncode == 0, done.stderr
    assert json.loads(cli("show", post_id).stdout)["status"] == "approved"


def test_mark_posted_requires_a_human_confirmation(cli, tmp_path: Path) -> None:
    cli("init")
    post_id = cli("add", "--caption", "hi").stdout.split()[2]
    cli("approve", post_id)
    refused = cli("mark-posted", post_id, extra_env={"SOCIAL_NO_CONFIRM": "", "CLAUDE_PLUGIN_ROOT": ""})
    assert refused.returncode == 2 and "must confirm" in refused.stderr
    assert json.loads(cli("show", post_id).stdout)["status"] == "approved"
    ok = cli("mark-posted", post_id, "--url", "https://instagram.com/p/x", "--yes",
             extra_env={"SOCIAL_NO_CONFIRM": "", "CLAUDE_PLUGIN_ROOT": ""})
    assert ok.returncode == 0, ok.stderr
    assert json.loads(cli("show", post_id).stdout)["status"] == "published"

