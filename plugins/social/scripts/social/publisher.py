"""Publish due posts through an Adapter: only API-publishable posts, resume in-flight ones, never duplicate.

The guarantees, in order of importance:
* only posts where ``models.is_api_publishable(post)`` is true start a new publish (approved, still-valid
  approval, not handed off by hand);
* a due post whose media is not all public https URLs is skipped (it stays ``approved``) before it is moved to
  ``publishing``, because the API cannot fetch local media;
* a post already in ``publishing`` resumes from its saved ``container_id`` and never creates a second one;
* the account's ``content_publishing_limit`` is read at run time (never hard-coded) and respected;
* ``--dry-run`` prints the plan and calls the adapter for nothing.
"""

from __future__ import annotations

import datetime as dt
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from social import models, queue_store
from social.adapters.base import Adapter, Limit, PublishError

DEFAULT_POLL_TIMEOUT = 300.0
DEFAULT_POLL_INTERVAL = 5.0
_MAX_INTERVAL = 30.0


@dataclass
class Outcome:
    """What a publish-due run did."""

    published: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    stopped: str = ""


# A run is serialized with an exclusive lock file next to the queue, so two processes on the same machine (a cron
# job and a manual run, say) can never publish the same post. It cannot see runs on other machines: a GitHub Action
# works in its own checkout, so do not publish one queue from both a laptop and an Action at the same time (the
# workflow template serializes its own runs with a `concurrency` group). The lock is created atomically; a crashed run's lock lapses after
# LOCK_STALE_SECONDS and the next run breaks it.
LOCK_STALE_SECONDS = 900.0


def lock_path(queue_path: str | Path) -> str:
    """The lock file for a queue: ``<queue>.lock``, next to the queue itself."""
    return f"{queue_path}.lock"


def _acquire_lock(path: str) -> bool:
    """Create the lock exclusively; True when this process now holds it. A stale lock is broken first."""
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        try:
            age = time.time() - os.stat(path).st_mtime
        except OSError:
            age = float("inf")
        if age <= LOCK_STALE_SECONDS:
            return False
        try:
            os.unlink(path)
        except OSError:
            return False
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return False
    with os.fdopen(fd, "w", encoding="utf-8") as lock:
        lock.write(str(os.getpid()))
    return True


def _release_lock(path: str) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


def _touch_lock(path: str) -> None:
    """Refresh the lock's age between posts, so a long run is never broken by another process."""
    try:
        os.utime(path, None)
    except OSError:
        pass


def has_local_media(post: models.Post) -> bool:
    """True when any media item is not a public https URL (API mode needs public https URLs)."""
    return any(not item.startswith("https://") for item in post.media)


def local_media_message(post: models.Post) -> str:
    """The message shown when a due post is skipped because it has local (non-https) media."""
    return f"post {post.id} has local media; host it at a public https URL or use handoff"


def run(
    queue_path: str | Path,
    adapter: Optional[Adapter],
    *,
    now: Optional[dt.datetime] = None,
    dry_run: bool = False,
    poll_timeout: float = DEFAULT_POLL_TIMEOUT,
    poll_interval: float = DEFAULT_POLL_INTERVAL,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    out: Callable[[str], None] = print,
) -> Outcome:
    """Publish (or resume) the posts that are due. Dry-run prints the plan and calls nothing.

    A real run (not a dry-run) holds an exclusive lock next to the queue so two processes never publish the same
    post; a second run stops instead of racing, and a crashed run's lock lapses on its own.
    """
    lock = lock_path(queue_path)
    holds_lock = False
    if adapter is not None and not dry_run:
        if not _acquire_lock(lock):
            stopped = Outcome()
            stopped.stopped = "another publish-due run is already active; wait for it to finish and try again"
            return stopped
        holds_lock = True
    try:
        queue = queue_store.load(queue_path)
        now_dt = now or dt.datetime.now(dt.timezone.utc)
        in_flight = [p for p in queue.posts if p.status == models.Status.PUBLISHING.value]
        due = [p for p in queue.posts if models.is_api_publishable(p) and _due(p, now_dt)]
        local = [p for p in due if has_local_media(p)]
        to_start = [p for p in due if not has_local_media(p)]
        outcome = Outcome()
        for post in local:  # the API cannot fetch local media, so skip it before moving it to publishing
            message = local_media_message(post)
            out(message)
            outcome.skipped.append(message)

        if dry_run:
            _print_plan(in_flight, to_start, bool(local), out)
            return outcome
        if not in_flight and not to_start:
            return outcome
        assert adapter is not None

        limit = _read_limit(adapter, outcome)
        if limit is None:
            return outcome
        remaining = (limit.total - limit.used) if limit.total else None

        # In-flight posts are resumed without re-checking is_approval_valid: the container already holds the
        # content that was approved when it was created, so a later approval check cannot change what it holds.
        start_ids = {p.id for p in to_start}
        for post in in_flight + to_start:
            if holds_lock:
                _touch_lock(lock)  # keep the lock fresh while a long run works
            if remaining is not None and remaining <= 0:
                outcome.stopped = f"publishing limit reached ({limit.used}/{limit.total})"
                break
            if post.id in start_ids:
                models.apply_transition(post, models.Status.PUBLISHING, by="publisher")
                queue_store.save(queue_path, queue)
            try:
                _publish_one(queue_path, queue, post, adapter, poll_timeout, poll_interval, sleep, clock)
                outcome.published.append(post.id)
                if remaining is not None:
                    remaining -= 1
            except PublishError as exc:
                post.error = exc.user_message()
                if exc.fatal:  # token/rate limit (or an unknown outcome): leave the status for a later resume
                    queue_store.save(queue_path, queue)
                    outcome.stopped = exc.user_message() + (" (outcome unknown)" if exc.unknown else "")
                    break
                if post.status == models.Status.PUBLISHING.value:
                    models.apply_transition(post, models.Status.FAILED, by="publisher")
                queue_store.save(queue_path, queue)
                outcome.failed.append(post.id)
        return outcome
    finally:
        if holds_lock:
            _release_lock(lock)


def _read_limit(adapter: Adapter, outcome: Outcome) -> Optional[Limit]:
    try:
        limit = adapter.publishing_limit()
    except PublishError as exc:
        outcome.stopped = exc.user_message()
        return None
    if limit.total and limit.used >= limit.total:
        outcome.stopped = f"publishing limit reached ({limit.used}/{limit.total}); nothing published"
        return None
    return limit


def _publish_one(queue_path, queue, post, adapter, poll_timeout, poll_interval, sleep, clock) -> None:
    if not post.container_id:  # resume uses the saved container; a fresh post creates one
        post.container_id = adapter.create_container(post)
        queue_store.save(queue_path, queue)  # the container id is saved before anything is published
    status = _wait_for_container(adapter, post.container_id, poll_timeout, poll_interval, sleep, clock)
    if status == "PUBLISHED":
        # It already went out on an earlier run (a lost reply). Record it; never publish it a second time.
        models.apply_transition(post, models.Status.PUBLISHED, by="publisher")
        post.error = ""
        queue_store.save(queue_path, queue)
        return
    remote_id = adapter.publish(post.container_id)
    models.apply_transition(post, models.Status.PUBLISHED, by="publisher")
    post.remote_id = remote_id
    post.error = ""
    queue_store.save(queue_path, queue)


def _wait_for_container(adapter, container_id, timeout, interval, sleep, clock) -> str:
    """Wait until the container is FINISHED or already PUBLISHED; return that status. ERROR/EXPIRED raise."""
    deadline = clock() + timeout
    wait = interval
    while True:
        status = adapter.container_status(container_id)
        if status in ("FINISHED", "PUBLISHED"):
            return status
        if status in ("ERROR", "EXPIRED"):
            raise PublishError(f"container {container_id} ended as {status}",
                               hint="the media was rejected or the container expired; fix it and try again",
                               fatal=False)
        if clock() >= deadline:
            raise PublishError(f"container {container_id} was not ready within {timeout:.0f}s",
                               hint="its status is still unknown; run publish-due again", fatal=True)
        sleep(wait)
        wait = min(wait * 1.5, _MAX_INTERVAL)


def _due(post: models.Post, now: dt.datetime) -> bool:
    if not post.scheduled_at:
        return True
    return _parse(post.scheduled_at) <= now


def _parse(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)


def _print_plan(in_flight, to_start, has_skip, out) -> None:
    if not in_flight and not to_start and not has_skip:
        out("nothing is due")
        return
    for post in in_flight:
        out(f"would resume post {post.id} from container {post.container_id or '(needs a new one)'}")
    for post in to_start:
        out(f"would publish post {post.id} ({post.kind})")
    if in_flight or to_start:
        out("would read the publishing limit before publishing")

