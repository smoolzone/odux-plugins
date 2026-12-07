"""The publisher: due posts only, resume without a second container, run-time limit, dry-run calls nothing."""

from __future__ import annotations

import datetime as dt
import os
import time
from pathlib import Path

from social import models, publisher, queue_store
from social.adapters.base import Limit, PublishError
from social.models import Post, Queue

NOW = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc)


def _approved(**kw) -> Post:
    post = Post(id=kw.pop("id", "p1"), kind=kw.pop("kind", "image"), caption="hi",
                media=kw.pop("media", ["https://x.test/a.jpg"]), **kw)
    models.apply_transition(post, models.Status.APPROVED, by="human")
    return post


class FakeAdapter:
    def __init__(self, *, status: str = "FINISHED", limit: Limit = Limit(0, 50),
                 create_error=None, publish_error=None) -> None:
        self.status = status
        self.limit = limit
        self.create_error = create_error
        self.publish_error = publish_error
        self.created: list[str] = []
        self.published: list[str] = []
        self.limit_calls = 0

    def create_container(self, post: Post) -> str:
        if self.create_error:
            raise self.create_error
        self.created.append(post.id)
        return f"container-{post.id}"

    def container_status(self, container_id: str) -> str:
        return self.status

    def publish(self, container_id: str) -> str:
        if self.publish_error:
            raise self.publish_error
        self.published.append(container_id)
        return f"media-{container_id}"

    def publishing_limit(self) -> Limit:
        self.limit_calls += 1
        return self.limit


def _queue(tmp_path: Path, *posts: Post) -> Path:
    path = tmp_path / "queue.json"
    queue_store.save(path, Queue(posts=list(posts)))
    return path


def test_publishes_a_due_approved_post(tmp_path: Path) -> None:
    path = _queue(tmp_path, _approved())
    adapter = FakeAdapter()
    outcome = publisher.run(path, adapter, now=NOW)
    assert outcome.published == ["p1"]
    reloaded = queue_store.load(path).posts[0]
    assert reloaded.status == "published" and reloaded.remote_id == "media-container-p1"
    assert adapter.created == ["p1"] and adapter.published == ["container-p1"]


def test_skips_a_handed_off_post(tmp_path: Path) -> None:
    post = _approved()
    post.handed_off_at = models.now_iso()
    adapter = FakeAdapter()
    assert publisher.run(_queue(tmp_path, post), adapter, now=NOW).published == []
    assert adapter.created == []


def test_skips_a_post_that_is_not_due(tmp_path: Path) -> None:
    post = _approved(scheduled_at="2026-12-09T09:00:00+00:00")
    adapter = FakeAdapter()
    assert publisher.run(_queue(tmp_path, post), adapter, now=NOW).published == []
    assert adapter.created == []


def test_resumes_from_the_saved_container_and_never_creates_another(tmp_path: Path) -> None:
    post = _approved()
    post.status = "publishing"
    post.container_id = "saved-container"
    adapter = FakeAdapter()
    outcome = publisher.run(_queue(tmp_path, post), adapter, now=NOW)
    assert outcome.published == ["p1"]
    assert adapter.created == []  # never a second container
    assert adapter.published == ["saved-container"]
    assert queue_store.load(tmp_path / "queue.json").posts[0].status == "published"


def test_a_publishing_post_without_a_container_creates_one(tmp_path: Path) -> None:
    post = _approved()
    post.status = "publishing"
    adapter = FakeAdapter()
    assert publisher.run(_queue(tmp_path, post), adapter, now=NOW).published == ["p1"]
    assert adapter.created == ["p1"]


def test_reads_the_limit_and_stops_when_reached(tmp_path: Path) -> None:
    path = _queue(tmp_path, _approved())
    adapter = FakeAdapter(limit=Limit(50, 50))
    outcome = publisher.run(path, adapter, now=NOW)
    assert outcome.published == [] and adapter.created == []
    assert adapter.limit_calls == 1 and "limit" in outcome.stopped.lower()


def test_dry_run_calls_nothing(tmp_path: Path) -> None:
    adapter = FakeAdapter()
    printed: list[str] = []
    outcome = publisher.run(_queue(tmp_path, _approved()), adapter, now=NOW, dry_run=True, out=printed.append)
    assert outcome.published == [] and adapter.limit_calls == 0 and adapter.created == []
    assert any("would publish post p1" in line for line in printed)


def test_a_media_error_marks_the_post_failed(tmp_path: Path) -> None:
    path = _queue(tmp_path, _approved())
    adapter = FakeAdapter(create_error=PublishError("bad media", hint="fix it", fatal=False))
    outcome = publisher.run(path, adapter, now=NOW)
    assert outcome.failed == ["p1"]
    assert queue_store.load(path).posts[0].status == "failed"


def test_a_fatal_error_leaves_the_post_for_a_later_resume(tmp_path: Path) -> None:
    path = _queue(tmp_path, _approved())
    adapter = FakeAdapter(create_error=PublishError("token expired", hint="refresh it", fatal=True))
    outcome = publisher.run(path, adapter, now=NOW)
    assert outcome.failed == [] and outcome.stopped
    assert queue_store.load(path).posts[0].status == "publishing"  # retryable, not lost


def test_resume_when_already_published_marks_it_without_publishing(tmp_path: Path) -> None:
    post = _approved()
    post.status = "publishing"
    post.container_id = "saved-container"
    adapter = FakeAdapter(status="PUBLISHED")
    outcome = publisher.run(_queue(tmp_path, post), adapter, now=NOW)
    assert outcome.published == ["p1"]
    assert adapter.published == []  # media_publish was never called
    reloaded = queue_store.load(tmp_path / "queue.json").posts[0]
    assert reloaded.status == "published" and reloaded.remote_id == ""


def test_a_server_error_on_publish_keeps_it_publishing(tmp_path: Path) -> None:
    path = _queue(tmp_path, _approved())
    adapter = FakeAdapter(publish_error=PublishError("could not confirm", hint="retry", fatal=True, unknown=True))
    outcome = publisher.run(path, adapter, now=NOW)
    assert outcome.failed == [] and outcome.stopped
    reloaded = queue_store.load(path).posts[0]
    assert reloaded.status == "publishing" and reloaded.container_id  # kept for the next run


def test_a_media_rejection_on_publish_marks_it_failed(tmp_path: Path) -> None:
    path = _queue(tmp_path, _approved())
    adapter = FakeAdapter(publish_error=PublishError("media rejected", hint="fix it", fatal=False))
    outcome = publisher.run(path, adapter, now=NOW)
    assert outcome.failed == ["p1"]
    assert queue_store.load(path).posts[0].status == "failed"


def test_a_post_with_local_media_is_skipped_and_stays_approved(tmp_path: Path) -> None:
    path = _queue(tmp_path, _approved(media=["media/photo.jpg"]))
    adapter = FakeAdapter()
    outcome = publisher.run(path, adapter, now=NOW, out=lambda _line: None)
    assert outcome.skipped == ["post p1 has local media; host it at a public https URL or use handoff"]
    assert outcome.published == [] and adapter.created == [] and adapter.published == []
    assert adapter.limit_calls == 0  # nothing to publish, so the adapter is never called
    assert queue_store.load(path).posts[0].status == "approved"  # not moved to publishing or failed


def test_dry_run_shows_the_local_media_skip(tmp_path: Path) -> None:
    adapter = FakeAdapter()
    printed: list[str] = []
    outcome = publisher.run(_queue(tmp_path, _approved(media=["media/photo.jpg"])), adapter,
                            now=NOW, dry_run=True, out=printed.append)
    assert "post p1 has local media; host it at a public https URL or use handoff" in printed
    assert outcome.published == [] and adapter.created == [] and adapter.limit_calls == 0


def test_a_local_post_is_skipped_while_an_https_post_publishes(tmp_path: Path) -> None:
    local = _approved(id="p1", media=["media/a.jpg"])
    remote = _approved(id="p2", media=["https://x.test/a.jpg"])
    outcome = publisher.run(_queue(tmp_path, local, remote), FakeAdapter(), now=NOW, out=lambda _line: None)
    assert outcome.published == ["p2"]
    assert len(outcome.skipped) == 1 and "p1" in outcome.skipped[0]
    statuses = {p.id: p.status for p in queue_store.load(tmp_path / "queue.json").posts}
    assert statuses == {"p1": "approved", "p2": "published"}


def test_a_second_run_while_another_holds_the_lock_stops(tmp_path: Path) -> None:
    path = _queue(tmp_path, _approved())
    Path(publisher.lock_path(path)).write_text("12345", encoding="utf-8")  # another process holds it
    adapter = FakeAdapter()
    outcome = publisher.run(path, adapter, now=NOW)
    assert "already active" in outcome.stopped
    assert adapter.created == [] and adapter.limit_calls == 0
    assert queue_store.load(path).posts[0].status == "approved"  # nothing changed


def test_a_stale_lock_is_broken_and_publishing_proceeds(tmp_path: Path) -> None:
    path = _queue(tmp_path, _approved())
    lock = Path(publisher.lock_path(path))
    lock.write_text("12345", encoding="utf-8")
    old = time.time() - publisher.LOCK_STALE_SECONDS - 10
    os.utime(lock, (old, old))
    outcome = publisher.run(path, FakeAdapter(), now=NOW)
    assert outcome.published == ["p1"]
    assert not lock.exists()  # released after the run
