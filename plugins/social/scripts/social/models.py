"""The social plug-in's data model: a ``Post``, its statuses, and the only allowed transitions.

Standard library only, Python 3.9+. Records are ``dataclasses``. The status values here are exactly the
strings written to ``queue.json``.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import secrets
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

PLATFORM = "instagram"
KINDS = frozenset({"image", "carousel", "reel", "story"})

# The current Instagram Graph API version, from
# https://developers.facebook.com/docs/graph-api/changelog (v27.0, introduced 2026-11-04).
GRAPH_API_VERSION = "v27.0"


class Status(str, Enum):
    """The lifecycle of a post."""

    DRAFT = "draft"
    APPROVED = "approved"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"


STATUS_VALUES = frozenset(s.value for s in Status)

# The only allowed moves. Anything else raises TransitionError. ``draft -> approved`` is additionally
# human-only: the guard hook and the CLI (which records ``by: "human"``) are the only ways to reach it.
ALLOWED_TRANSITIONS: dict[Status, frozenset[Status]] = {
    Status.DRAFT: frozenset({Status.APPROVED}),
    Status.APPROVED: frozenset({Status.DRAFT, Status.PUBLISHING}),
    Status.PUBLISHING: frozenset({Status.PUBLISHED, Status.FAILED}),
    Status.FAILED: frozenset({Status.DRAFT}),
}


class TransitionError(ValueError):
    """A post moved between two statuses that are not allowed."""


@dataclass
class HistoryEntry:
    """One status change: when it happened, what it became, and who did it."""

    at: str  # ISO 8601 with a UTC offset
    status: str
    by: str


@dataclass
class Post:
    """A queued Instagram post. ``extra`` holds unknown fields so they survive a save."""

    id: str
    platform: str = PLATFORM
    kind: str = "image"
    caption: str = ""
    alt_text: str = ""
    media: list[str] = field(default_factory=list)
    scheduled_at: str = ""
    status: str = Status.DRAFT.value
    history: list[HistoryEntry] = field(default_factory=list)
    container_id: str = ""
    remote_id: str = ""
    error: str = ""
    approved_hash: str = ""
    handed_off_at: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


# Fields the queue validates; anything else on a post is kept in ``extra``.
KNOWN_FIELDS = frozenset(
    {
        "id",
        "platform",
        "kind",
        "caption",
        "alt_text",
        "media",
        "scheduled_at",
        "status",
        "history",
        "container_id",
        "remote_id",
        "error",
        "approved_hash",
        "handed_off_at",
    }
)


@dataclass
class Queue:
    """The whole queue file: ``{"version": 1, "posts": [...]}``."""

    version: int = 1
    posts: list[Post] = field(default_factory=list)


def new_post_id() -> str:
    """A short random id for a post (8 hex characters)."""
    return secrets.token_hex(4)


def now_iso() -> str:
    """The current time as ISO 8601 with a UTC offset, for history entries."""
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def can_transition(current: Status, target: Status) -> bool:
    """True when moving a post from ``current`` to ``target`` is allowed."""
    return target in ALLOWED_TRANSITIONS.get(current, frozenset())


def apply_transition(post: Post, target: Status, by: str, at: str | None = None) -> None:
    """Move ``post`` to ``target`` and record the move in its history.

    Raises ``TransitionError`` when the move is not allowed.
    """
    current = Status(post.status)
    if not can_transition(current, target):
        raise TransitionError(f"post {post.id}: cannot move from {current.value} to {target.value}")
    post.status = target.value
    if target is Status.APPROVED:
        post.approved_hash = content_fingerprint(post)  # snapshot the content a human approved
        post.handed_off_at = ""  # a fresh approval has not been handed off
    elif target is Status.DRAFT:
        post.approved_hash = ""  # back in draft: there is no approval
        post.handed_off_at = ""  # ...and no handoff
    post.history.append(HistoryEntry(at=at or now_iso(), status=target.value, by=by))


def is_valid_scheduled_at(value: str) -> bool:
    """True when ``value`` is empty or an ISO 8601 timestamp with a UTC offset."""
    if value == "":
        return True
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def content_fingerprint(post: Post) -> str:
    """A stable sha256 of the fields a human approves: kind, caption, alt_text, media, scheduled_at."""
    payload = {
        "kind": post.kind,
        "caption": post.caption,
        "alt_text": post.alt_text,
        "media": list(post.media),
        "scheduled_at": post.scheduled_at,
    }
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def is_approval_valid(post: Post) -> bool:
    """True when the post still matches the content a human approved (its ``approved_hash``)."""
    return post.approved_hash != "" and post.approved_hash == content_fingerprint(post)


def approval_note(post: Post) -> str:
    """A short note for list/show: '' when fine, else 'approval void, content changed'."""
    if post.approved_hash and not is_approval_valid(post):
        return "approval void, content changed"
    return ""


def is_api_publishable(post: Post) -> bool:
    """True when an API publisher may post this: approved, still valid, and not handed off by hand."""
    return post.status == Status.APPROVED.value and is_approval_valid(post) and not post.handed_off_at


def handoff_note(post: Post) -> str:
    """A short note for list/show: 'handed off, waiting for mark-posted' once handed off, else ''."""
    if post.handed_off_at and post.status == Status.APPROVED.value:
        return "handed off, waiting for mark-posted"
    return ""


def published_note(post: Post) -> str:
    """A short note for list/show when a post is published but its media id was never recorded."""
    if post.status == Status.PUBLISHED.value and not post.remote_id:
        return "published, but the media id is unknown"
    return ""
