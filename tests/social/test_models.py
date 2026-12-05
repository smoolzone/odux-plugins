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


def test_approving_snapshots_the_content_and_a_change_voids_it() -> None:
    post = Post(id="abcd1234", kind="image", caption="First", media=["m.jpg"])
    models.apply_transition(post, Status.APPROVED, by="human")
    assert post.approved_hash and models.is_approval_valid(post)
    assert models.approval_note(post) == ""
    post.caption = "Edited after approval"
    assert not models.is_approval_valid(post)
    assert models.approval_note(post) == "approval void, content changed"


def test_unapproving_clears_the_approval() -> None:
    post = Post(id="abcd1234")
    models.apply_transition(post, Status.APPROVED, by="human")
    models.apply_transition(post, Status.DRAFT, by="human")
    assert post.approved_hash == ""
    assert not models.is_approval_valid(post)
    assert models.approval_note(post) == ""


def test_fingerprint_covers_the_approved_fields_only() -> None:
    post = Post(id="abcd1234", caption="same")
    first = models.content_fingerprint(post)
    post.status = "approved"  # status is not approved content
    assert models.content_fingerprint(post) == first
    post.caption = "different"
    assert models.content_fingerprint(post) != first


def test_handoff_makes_it_unpublishable_by_api() -> None:
    post = Post(id="abcd1234")
    models.apply_transition(post, Status.APPROVED, by="human")
    assert models.is_api_publishable(post)  # approved, still valid, not handed off
    post.handed_off_at = models.now_iso()
    assert not models.is_api_publishable(post)  # Phase 3 must skip a handed-off post
    assert models.handoff_note(post) == "handed off, waiting for mark-posted"


def test_unapproving_clears_the_handoff() -> None:
    post = Post(id="abcd1234")
    models.apply_transition(post, Status.APPROVED, by="human")
    post.handed_off_at = models.now_iso()
    models.apply_transition(post, Status.DRAFT, by="human")
    assert post.handed_off_at == ""
    assert models.handoff_note(post) == ""


def test_api_publish_requires_a_valid_approval() -> None:
    post = Post(id="abcd1234")
    models.apply_transition(post, Status.APPROVED, by="human")
    post.caption = "changed after approval"  # voids the approval
    assert not models.is_api_publishable(post)


def test_published_note_when_the_media_id_is_unknown() -> None:
    post = Post(id="p1", status="published", remote_id="")
    assert models.published_note(post) == "published, but the media id is unknown"
    post.remote_id = "17900000000000000"
    assert models.published_note(post) == ""
