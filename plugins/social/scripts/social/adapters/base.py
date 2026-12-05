"""The Adapter protocol: the platform operations the publisher needs, and the error it raises.

The publisher depends only on this protocol, so it never imports a specific platform. ``instagram.py`` is the
Instagram implementation. An error carries a ``hint`` (what the user should do next) and a ``fatal`` flag (a
fatal error stops the whole run; a non-fatal one marks that one post failed).
"""

from __future__ import annotations

from typing import NamedTuple, Protocol

from social.models import Post

# Media-insight metrics that exist in the current docs and apply to API-published media (FEED posts and
# REELS). Source: https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-media/insights
# (impressions is deprecated for media after 2024-07-02; total_*/views are Facebook-Login-only or in development).
INSIGHT_METRICS = ("reach", "likes", "comments", "saved", "shares")


class Limit(NamedTuple):
    """How many posts the account has published (``used``) out of its rolling ``total`` (0 when unknown)."""

    used: int
    total: int


class PublishError(Exception):
    """A publish step failed.

    ``hint`` is the next step for the user; ``fatal`` stops the whole run; ``unknown`` means we could not tell
    whether the publish actually happened (a lost reply, a timeout or a server error), so it must never be
    marked failed and must never be retried blindly.
    """

    def __init__(self, message: str, *, hint: str = "", fatal: bool = False, unknown: bool = False) -> None:
        super().__init__(message)
        self.hint = hint
        self.fatal = fatal
        self.unknown = unknown

    def user_message(self) -> str:
        """The message to show the user, with the hint appended when there is one."""
        return f"{self} - {self.hint}" if self.hint else str(self)


class Adapter(Protocol):
    """What the publisher needs from a platform adapter."""

    def create_container(self, post: Post) -> str:
        """Create a media container for ``post`` and return its id."""
        ...

    def container_status(self, container_id: str) -> str:
        """The container's status: ``FINISHED``, ``IN_PROGRESS``, ``ERROR``, ``EXPIRED`` or ``PUBLISHED``."""
        ...

    def publish(self, container_id: str) -> str:
        """Publish a finished container and return the published media id."""
        ...

    def publishing_limit(self) -> Limit:
        """The account's publishing usage and total, read at run time."""
        ...

    def insights(self, media_id: str) -> dict:
        """Return the documented media-insight metrics for a published media id, e.g. ``{"reach": 12}``."""
        ...
