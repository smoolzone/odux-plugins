"""The report: which posts, which metrics, and the Markdown it writes (no network)."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from social import models, queue_store, report
from social.adapters.base import INSIGHT_METRICS, PublishError
from social.models import HistoryEntry, Post, Queue

NOW = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc)


def _published(pid: str, *, remote_id: str, when: str = "2026-12-03T09:00:00+00:00", kind: str = "image") -> Post:
    post = Post(id=pid, kind=kind, caption="hello world", media=["https://x.test/a.jpg"])
    post.history = [
        HistoryEntry(at=when, status="approved", by="human"),
        HistoryEntry(at=when, status="published", by="publisher"),
    ]
    post.status = "published"
    post.remote_id = remote_id
    return post


class FakeAdapter:
    def __init__(self, metrics: dict | None = None, error: PublishError | None = None) -> None:
        self.metrics = metrics if metrics is not None else {"reach": 120, "likes": 15, "comments": 2,
                                                             "saved": 4, "shares": 1}
        self.error = error
        self.called: list[str] = []

    def insights(self, media_id: str) -> dict:
        self.called.append(media_id)
        if self.error:
            raise self.error
        return self.metrics


def _write_queue(tmp_path: Path, *posts: Post) -> Path:
    path = tmp_path / "queue.json"
    queue_store.save(path, Queue(posts=list(posts)))
    return path


def test_only_documented_metrics_are_used() -> None:
    assert INSIGHT_METRICS == ("reach", "likes", "comments", "saved", "shares")
    assert "impressions" not in INSIGHT_METRICS


def test_published_at_reads_the_history() -> None:
    assert report.published_at(_published("p1", remote_id="179")) == dt.datetime(
        2026, 12, 3, 9, 0, tzinfo=dt.timezone.utc
    )


def test_recent_published_filters_by_status_and_date() -> None:
    old = _published("p1", remote_id="1", when="2026-11-01T09:00:00+00:00")
    new = _published("p2", remote_id="2")
    draft = Post(id="p3")
    assert [p.id for p in report.recent_published([old, new, draft], NOW, 7)] == ["p2"]


def test_report_writes_a_table_for_api_posts(tmp_path: Path) -> None:
    _write_queue(tmp_path, _published("p1", remote_id="179"))
    adapter = FakeAdapter()
    path = report.run(tmp_path, adapter, days=7, now=NOW)
    assert path == tmp_path / "reports" / "2026-12-05.md"
    text = path.read_text(encoding="utf-8")
    assert adapter.called == ["179"]
    assert "## p1 - image, published 2026-12-03" in text
    assert "| reach | 120 |" in text and "| likes | 15 |" in text


def test_report_lists_handoff_posts_without_metrics(tmp_path: Path) -> None:
    _write_queue(tmp_path, _published("p1", remote_id="https://instagram.com/p/x"))
    adapter = FakeAdapter()
    text = report.run(tmp_path, adapter, days=7, now=NOW).read_text(encoding="utf-8")
    assert adapter.called == []  # a URL is not a media id, so no insights are fetched
    assert "posted by hand (no API insights)" in text


def test_report_notes_an_insights_error(tmp_path: Path) -> None:
    _write_queue(tmp_path, _published("p1", remote_id="179"))
    adapter = FakeAdapter(error=PublishError("no permission", hint="add instagram_manage_insights", fatal=True))
    text = report.run(tmp_path, adapter, days=7, now=NOW).read_text(encoding="utf-8")
    assert "no permission" in text


def test_report_with_nothing_published(tmp_path: Path) -> None:
    _write_queue(tmp_path, Post(id="p1"))  # a draft
    text = report.run(tmp_path, FakeAdapter(), days=7, now=NOW).read_text(encoding="utf-8")
    assert "No posts were published" in text
