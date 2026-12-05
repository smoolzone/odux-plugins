"""The data model: statuses, the only allowed transitions, and Post helpers."""

from __future__ import annotations

import pytest

from social import models
from social.models import Post, Status, TransitionError


def test_status_values_match_the_queue_strings() -> None:
    assert models.STATUS_VALUES == {"draft", "approved", "publishing", "published", "failed"}


@pytest.mark.parametrize(
    ("current", "target", "allowed"),
    [
        ("draft", "approved", True),
        ("approved", "draft", True),
        ("approved", "publishing", True),
        ("publishing", "published", True),
        ("publishing", "failed", True),
        ("failed", "draft", True),
        # everything else is forbidden
        ("draft", "publishing", False),
        ("draft", "published", False),
        ("draft", "failed", False),
        ("draft", "draft", False),
        ("approved", "published", False),
        ("approved", "approved", False),
        ("publishing", "draft", False),
        ("publishing", "publishing", False),
        ("published", "draft", False),
        ("published", "published", False),
        ("failed", "failed", False),
        ("failed", "published", False),
    ],
)
def test_only_the_allowed_transitions_pass(current: str, target: str, allowed: bool) -> None:
    assert models.can_transition(Status(current), Status(target)) is allowed


def test_apply_transition_updates_status_and_records_human() -> None:
    post = Post(id="abcd1234", caption="hello")
    models.apply_transition(post, Status.APPROVED, by="human", at="2026-12-05T10:00:00+00:00")
    assert post.status == "approved"
    assert post.history == [models.HistoryEntry(at="2026-12-05T10:00:00+00:00", status="approved", by="human")]


def test_apply_transition_rejects_a_forbidden_move() -> None:
    post = Post(id="abcd1234")
    with pytest.raises(TransitionError, match="cannot move from draft to published"):
        models.apply_transition(post, Status.PUBLISHED, by="human")


def test_new_post_id_is_short_and_unique() -> None:
    ids = {models.new_post_id() for _ in range(1000)}
    assert len(ids) == 1000
    assert all(len(i) == 8 for i in ids)


@pytest.mark.parametrize(
    ("value", "valid"),
    [
        ("", True),  # unscheduled is fine
        ("2026-12-10T09:00:00+00:00", True),
        ("2026-12-10T09:00:00-05:00", True),
        ("2026-12-10T09:00:00Z", True),
        ("2026-12-10T09:00:00", False),  # naive, no offset
        ("2026-12-10", False),  # date only
        ("tomorrow", False),
    ],
)
def test_scheduled_at_validation(value: str, valid: bool) -> None:
    assert models.is_valid_scheduled_at(value) is valid


def test_post_defaults_are_a_draft_instagram_post() -> None:
    post = Post(id="abcd1234")
    assert post.platform == "instagram"
    assert post.kind == "image"
    assert post.status == "draft"
    assert post.media == [] and post.history == []
