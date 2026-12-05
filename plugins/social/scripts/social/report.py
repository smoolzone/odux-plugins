"""Build a short Markdown insights report for posts published in the last N days.

Only media-insight metrics that exist in the current docs and apply to API-published media (FEED posts and
REELS) are used: reach, likes, comments, saved, shares.
https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-media/insights
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Optional

from social import models, queue_store
from social.adapters.base import INSIGHT_METRICS, Adapter, PublishError


def _parse(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)


def published_at(post: models.Post) -> Optional[dt.datetime]:
    """When the post became 'published' (its history's last published entry), or None."""
    for entry in reversed(post.history):
        if entry.status == models.Status.PUBLISHED.value:
            try:
                return _parse(entry.at)
            except ValueError:
                return None
    return None


def is_media_id(remote_id: str) -> bool:
    """True when ``remote_id`` looks like an Instagram media id (digits), which insights can be fetched for."""
    return bool(remote_id) and remote_id.isdigit()


def recent_published(posts: list, now: dt.datetime, days: int) -> list:
    """Published posts whose published time is within the last ``days`` days, newest first."""
    since = now - dt.timedelta(days=days)
    found = []
    for post in posts:
        if post.status != models.Status.PUBLISHED.value:
            continue
        at = published_at(post)
        if at is not None and at >= since:
            found.append((at, post))
    found.sort(key=lambda pair: pair[0], reverse=True)
    return [post for _, post in found]


def collect(content_root: Path, adapter: Adapter, *, days: int, now: dt.datetime) -> list:
    """For each recent published post: fetch insights when it has a media id, else note why there are none."""
    queue = queue_store.load(content_root / "queue.json")
    rows = []
    for post in recent_published(queue.posts, now, days):
        if not is_media_id(post.remote_id):
            rows.append({"post": post, "metrics": None, "note": "posted by hand (no API insights)"})
            continue
        try:
            metrics = adapter.insights(post.remote_id)
        except PublishError as exc:
            rows.append({"post": post, "metrics": None, "note": exc.user_message()})
            if exc.fatal:
                break
        else:
            rows.append({"post": post, "metrics": metrics, "note": ""})
    return rows


def run(content_root: Path, adapter: Adapter, *, days: int = 7, now: Optional[dt.datetime] = None) -> Path:
    """Collect insights and write ``<content>/reports/<date>.md``; return the report path."""
    now = now or dt.datetime.now(dt.timezone.utc)
    rows = collect(content_root, adapter, days=days, now=now)
    folder = content_root / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{now.date().isoformat()}.md"
    path.write_text(_markdown(rows, now, days), encoding="utf-8")
    return path


def _markdown(rows: list, now: dt.datetime, days: int) -> str:
    since = (now - dt.timedelta(days=days)).date().isoformat()
    lines = [f"# Instagram report - {now.date().isoformat()}", "",
             f"Posts published in the last {days} days (since {since}).", ""]
    if not rows:
        lines.append("No posts were published in this period.")
        return "\n".join(lines) + "\n"
    for row in rows:
        lines.extend(_section(row))
    return "\n".join(lines) + "\n"


def _section(row: dict) -> list:
    post = row["post"]
    at = published_at(post)
    when = at.date().isoformat() if at else "unknown"
    caption = " ".join(post.caption.split())
    if len(caption) > 140:
        caption = caption[:139] + "..."
    lines = [f"## {post.id} - {post.kind}, published {when}"]
    if caption:
        lines.append(f'Caption: "{caption}"')
    lines.append("")
    if row["metrics"]:
        lines.append("| Metric | Value |")
        lines.append("| --- | --- |")
        lines.extend(f"| {name} | {row['metrics'][name]} |" for name in INSIGHT_METRICS if name in row["metrics"])
    else:
        lines.append(f"_{row['note'] or 'no insights returned'}_")
    lines.append("")
    return lines
