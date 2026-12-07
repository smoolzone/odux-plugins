"""Load, validate and save the post queue (``<content_dir>/queue.json``), written atomically.

Standard library only. Validation keeps unknown post fields and rejects bad values of known fields,
naming the post id and the field, so a corrupt queue never silently loses or misreads a post.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from social import models
from social.models import HistoryEntry, Post, Queue

DEFAULT_CONTENT_DIR = "social"


class QueueError(ValueError):
    """The queue file is missing, unreadable, or not valid."""


class FieldError(QueueError):
    """A known field of a post has a bad value; the message names the post id and the field."""


def content_dir(cwd: str | Path | None = None, env: dict[str, str] | None = None) -> Path:
    """The content folder: the ``content_dir`` option, under the project root.

    The option comes from Claude Code as ``CLAUDE_PLUGIN_OPTION_CONTENT_DIR``; ``SOCIAL_CONTENT_DIR`` is
    a fallback for scripted runs (CI, schedulers) that don't answer ``/plugin configure``.
    """
    env = os.environ if env is None else env
    value = env.get("CLAUDE_PLUGIN_OPTION_CONTENT_DIR") or env.get("SOCIAL_CONTENT_DIR") or DEFAULT_CONTENT_DIR
    base = Path(cwd) if cwd is not None else Path.cwd()
    return base / value


def queue_path(cwd: str | Path | None = None, env: dict[str, str] | None = None) -> Path:
    """The path of the queue file for the project at ``cwd``."""
    return content_dir(cwd, env) / "queue.json"


def load(path: str | Path) -> Queue:
    """Read and validate the queue at ``path``; a missing file is an empty queue."""
    p = Path(path)
    if not p.exists():
        return Queue()
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise QueueError(f"{p}: cannot read the queue: {exc}") from exc
    return from_dict(raw)


def from_dict(raw: Any) -> Queue:
    """Validate a parsed queue document and turn it into a ``Queue``."""
    if not isinstance(raw, dict):
        raise QueueError("queue.json must be a JSON object with 'version' and 'posts'")
    if raw.get("version") != 1:
        raise QueueError(f"queue.json version {raw.get('version')!r} is not supported (expected 1)")
    posts_raw = raw.get("posts", [])
    if not isinstance(posts_raw, list):
        raise QueueError("queue.json 'posts' must be a list")
    return Queue(version=1, posts=[post_from_dict(p) for p in posts_raw])


def post_from_dict(raw: Any) -> Post:
    """Validate one post document; unknown fields are kept, bad known fields raise ``FieldError``."""
    if not isinstance(raw, dict):
        raise FieldError("post: must be a JSON object")
    pid = raw.get("id", "")
    if not isinstance(pid, str) or not pid:
        raise FieldError("post: field 'id' is required and must be a non-empty string")

    extra = {k: v for k, v in raw.items() if k not in models.KNOWN_FIELDS}
    post = Post(
        id=pid,
        platform=_string(raw, pid, "platform", default=models.PLATFORM),
        kind=_string(raw, pid, "kind", default="image"),
        caption=_string(raw, pid, "caption", default=""),
        alt_text=_string(raw, pid, "alt_text", default=""),
        media=_string_list(raw, pid, "media"),
        scheduled_at=_string(raw, pid, "scheduled_at", default=""),
        status=_status(raw, pid),
        history=_history(raw, pid),
        container_id=_string(raw, pid, "container_id", default=""),
        remote_id=_string(raw, pid, "remote_id", default=""),
        error=_string(raw, pid, "error", default=""),
        approved_hash=_string(raw, pid, "approved_hash", default=""),
        handed_off_at=_string(raw, pid, "handed_off_at", default=""),
        extra=extra,
    )

    if post.platform != models.PLATFORM:
        raise FieldError(f"post {pid}: field 'platform' must be 'instagram'")
    if post.kind not in models.KINDS:
        raise FieldError(f"post {pid}: field 'kind' is {post.kind!r}; expected one of {sorted(models.KINDS)}")
    if not models.is_valid_scheduled_at(post.scheduled_at):
        raise FieldError(f"post {pid}: field 'scheduled_at' must be ISO 8601 with a UTC offset")
    return post


def to_dict(queue: Queue) -> dict:
    """Serialize a ``Queue`` back to the queue document shape."""
    return {"version": queue.version, "posts": [post_to_dict(p) for p in queue.posts]}


def post_to_dict(post: Post) -> dict:
    """Serialize one post, re-attaching any unknown fields it carried in."""
    data = {
        "id": post.id,
        "platform": post.platform,
        "kind": post.kind,
        "caption": post.caption,
        "alt_text": post.alt_text,
        "media": list(post.media),
        "scheduled_at": post.scheduled_at,
        "status": post.status,
        "history": [{"at": h.at, "status": h.status, "by": h.by} for h in post.history],
        "container_id": post.container_id,
        "remote_id": post.remote_id,
        "error": post.error,
        "approved_hash": post.approved_hash,
        "handed_off_at": post.handed_off_at,
    }
    data.update(post.extra)
    return data


def save(path: str | Path, queue: Queue) -> None:
    """Write the queue atomically: a temp file in the same folder, then ``os.replace``."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(to_dict(queue), indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(p.parent), prefix=p.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())  # the bytes hit disk before the rename, so a crash cannot leave a truncated queue
        os.replace(tmp_name, p)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _string(raw: dict, pid: str, name: str, default: str) -> str:
    value = raw.get(name, default)
    if not isinstance(value, str):
        raise FieldError(f"post {pid}: field '{name}' must be a string")
    return value


def _string_list(raw: dict, pid: str, name: str) -> list[str]:
    value = raw.get(name, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise FieldError(f"post {pid}: field '{name}' must be a list of strings")
    return value


def _status(raw: dict, pid: str) -> str:
    value = raw.get("status", "draft")
    if value not in models.STATUS_VALUES:
        raise FieldError(f"post {pid}: field 'status' is {value!r}; expected one of {sorted(models.STATUS_VALUES)}")
    return value


def _history(raw: dict, pid: str) -> list[HistoryEntry]:
    value = raw.get("history", [])
    if not isinstance(value, list):
        raise FieldError(f"post {pid}: field 'history' must be a list")
    entries: list[HistoryEntry] = []
    for entry in value:
        if not isinstance(entry, dict):
            raise FieldError(f"post {pid}: field 'history' entries must be objects")
        at, status, by = entry.get("at", ""), entry.get("status", ""), entry.get("by", "")
        if not all(isinstance(x, str) for x in (at, status, by)):
            raise FieldError(f"post {pid}: field 'history' entries need 'at', 'status' and 'by' strings")
        if status not in models.STATUS_VALUES:
            raise FieldError(f"post {pid}: field 'history' status {status!r} is invalid")
        entries.append(HistoryEntry(at=at, status=status, by=by))
    return entries

