"""The queue store: load, validate, keep unknown fields, and write atomically."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from social import queue_store
from social.queue_store import FieldError, QueueError


def test_load_missing_file_is_an_empty_queue(tmp_path: Path) -> None:
    queue = queue_store.load(tmp_path / "queue.json")
    assert queue.version == 1 and queue.posts == []


def test_load_parses_a_valid_queue(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "posts": [
                    {
                        "id": "abcd1234",
                        "kind": "reel",
                        "caption": "hi",
                        "scheduled_at": "2026-12-10T09:00:00+00:00",
                        "status": "draft",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    queue = queue_store.load(path)
    assert len(queue.posts) == 1
    assert queue.posts[0].id == "abcd1234" and queue.posts[0].kind == "reel"


def test_unknown_fields_are_kept_across_a_save(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    path.write_text(
        json.dumps({"version": 1, "posts": [{"id": "abcd1234", "hashtags": ["#x"], "future": {"n": 1}}]}),
        encoding="utf-8",
    )
    queue = queue_store.load(path)
    assert queue.posts[0].extra == {"hashtags": ["#x"], "future": {"n": 1}}
    queue_store.save(path, queue)
    reloaded = json.loads(path.read_text(encoding="utf-8"))
    assert reloaded["posts"][0]["hashtags"] == ["#x"]
    assert reloaded["posts"][0]["future"] == {"n": 1}


@pytest.mark.parametrize(
    ("field", "bad", "needle"),
    [
        ("status", "banana", "status"),
        ("kind", "meme", "kind"),
        ("platform", "tiktok", "platform"),
        ("media", "not-a-list", "media"),
        ("scheduled_at", "tomorrow", "scheduled_at"),
    ],
)
def test_bad_fields_error_naming_the_post_id_and_field(tmp_path: Path, field: str, bad: object, needle: str) -> None:
    path = tmp_path / "queue.json"
    post = {"id": "abcd1234", field: bad}
    path.write_text(json.dumps({"version": 1, "posts": [post]}), encoding="utf-8")
    with pytest.raises(FieldError) as exc:
        queue_store.load(path)
    assert "abcd1234" in str(exc.value) and needle in str(exc.value)


def test_missing_id_is_a_field_error(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    path.write_text(json.dumps({"version": 1, "posts": [{"caption": "no id"}]}), encoding="utf-8")
    with pytest.raises(FieldError, match="id"):
        queue_store.load(path)


def test_unsupported_version_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    path.write_text(json.dumps({"version": 2, "posts": []}), encoding="utf-8")
    with pytest.raises(QueueError, match="version 2"):
        queue_store.load(path)


def test_save_is_atomic_and_round_trips(tmp_path: Path) -> None:
    from social.models import Post, Queue

    path = tmp_path / "sub" / "queue.json"
    queue_store.save(path, Queue(posts=[Post(id="abcd1234", caption="hi")]))
    assert json.loads(path.read_text(encoding="utf-8"))["posts"][0]["caption"] == "hi"
    # no leftover temp files
    leftovers = [p for p in path.parent.iterdir() if p.name.endswith(".tmp")]
    assert leftovers == []


def test_content_dir_resolution(tmp_path: Path) -> None:
    assert queue_store.content_dir(tmp_path, {}).name == "social"  # default
    assert queue_store.content_dir(tmp_path, {"SOCIAL_CONTENT_DIR": "content"}).name == "content"
    assert queue_store.content_dir(tmp_path, {"CLAUDE_PLUGIN_OPTION_CONTENT_DIR": "blog"}).name == "blog"
    # the Claude Code option wins over the fallback
    assert queue_store.content_dir(tmp_path, {"SOCIAL_CONTENT_DIR": "x", "CLAUDE_PLUGIN_OPTION_CONTENT_DIR": "y"}).name == "y"


def test_approved_hash_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    path.write_text(
        json.dumps({"version": 1, "posts": [{"id": "abcd1234", "approved_hash": "deadbeef"}]}), encoding="utf-8"
    )
    queue = queue_store.load(path)
    assert queue.posts[0].approved_hash == "deadbeef"
    queue_store.save(path, queue)
    assert json.loads(path.read_text(encoding="utf-8"))["posts"][0]["approved_hash"] == "deadbeef"


def test_missing_approved_hash_defaults_to_empty(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    path.write_text(json.dumps({"version": 1, "posts": [{"id": "abcd1234"}]}), encoding="utf-8")
    assert queue_store.load(path).posts[0].approved_hash == ""


def test_handed_off_at_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "queue.json"
    post = {"id": "abcd1234", "handed_off_at": "2026-12-05T10:00:00+00:00"}
    path.write_text(json.dumps({"version": 1, "posts": [post]}), encoding="utf-8")
    queue = queue_store.load(path)
    assert queue.posts[0].handed_off_at == "2026-12-05T10:00:00+00:00"
    queue_store.save(path, queue)
    assert json.loads(path.read_text(encoding="utf-8"))["posts"][0]["handed_off_at"] == "2026-12-05T10:00:00+00:00"
