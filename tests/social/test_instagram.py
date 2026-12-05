"""The Instagram adapter: Graph API calls in, PublishError with a hint out."""

from __future__ import annotations

import json
import urllib.parse

import pytest

from social.adapters.base import INSIGHT_METRICS, PublishError
from social.adapters.instagram import DEFAULT_HOST, InstagramAdapter, adapter_from_env
from social.models import Post


def _reply(status: int, body: dict) -> tuple[int, bytes]:
    return status, json.dumps(body).encode()


class Recorder:
    def __init__(self, *replies: tuple[int, bytes]) -> None:
        self.replies = list(replies)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        if len(self.replies) > 1:
            return self.replies.pop(0)
        return self.replies[0]


def _adapter(transport) -> InstagramAdapter:
    return InstagramAdapter(user_id="17841", token="SECRET", version="v27.0", transport=transport,
                            sleep=lambda _seconds: None)


def _form(request) -> dict:
    return dict(urllib.parse.parse_qsl((request.data or b"").decode()))


def test_creates_an_image_container_with_alt_text() -> None:
    transport = Recorder(_reply(200, {"id": "c1"}))
    post = Post(id="p1", kind="image", caption="hi", alt_text="a cat", media=["https://x.test/a.jpg"])
    assert _adapter(transport).create_container(post) == "c1"
    request = transport.requests[0]
    assert request.method == "POST" and "17841/media" in request.full_url
    assert _form(request) == {"caption": "hi", "image_url": "https://x.test/a.jpg", "alt_text": "a cat"}


def test_creates_a_reel_container() -> None:
    transport = Recorder(_reply(200, {"id": "c2"}))
    post = Post(id="p2", kind="reel", caption="hi", media=["https://x.test/a.mp4"])
    assert _adapter(transport).create_container(post) == "c2"
    assert _form(transport.requests[0]) == {"caption": "hi", "media_type": "REELS", "video_url": "https://x.test/a.mp4"}


def test_creates_carousel_children_then_the_carousel() -> None:
    transport = Recorder(_reply(200, {"id": "child1"}), _reply(200, {"id": "child2"}), _reply(200, {"id": "carousel"}))
    post = Post(id="p3", kind="carousel", caption="hi", media=["https://x.test/a.jpg", "https://x.test/b.jpg"])
    assert _adapter(transport).create_container(post) == "carousel"
    assert len(transport.requests) == 3
    last = _form(transport.requests[-1])
    assert last["media_type"] == "CAROUSEL" and last["children"] == "child1,child2"


def test_local_media_is_refused_and_suggests_handoff() -> None:
    transport = Recorder()  # nothing should be requested
    post = Post(id="p4", kind="image", caption="hi", media=["media/a.jpg"])
    with pytest.raises(PublishError) as exc:
        _adapter(transport).create_container(post)
    assert not exc.value.fatal
    assert "handoff" in exc.value.hint.lower()
    assert transport.requests == []


def test_stories_are_refused() -> None:
    with pytest.raises(PublishError, match="stories"):
        _adapter(Recorder()).create_container(Post(id="p5", kind="story", media=["https://x.test/a.jpg"]))


def test_publishes_a_container() -> None:
    transport = Recorder(_reply(200, {"id": "media9"}))
    assert _adapter(transport).publish("c1") == "media9"
    assert _form(transport.requests[0]) == {"creation_id": "c1"}


def test_reads_the_publishing_limit_at_run_time() -> None:
    body = {"data": [{"quota_usage": 7, "config": {"quota_total": 50, "quota_duration": 86400}}]}
    limit = _adapter(Recorder(_reply(200, body))).publishing_limit()
    assert (limit.used, limit.total) == (7, 50)


def test_container_status() -> None:
    assert _adapter(Recorder(_reply(200, {"status_code": "FINISHED"}))).container_status("c1") == "FINISHED"


@pytest.mark.parametrize(
    ("status", "body", "fatal", "needle"),
    [
        (400, {"error": {"code": 190, "message": "expired"}}, True, "token"),
        (400, {"error": {"code": 10, "message": "no permission"}}, True, "permission"),
        (429, {"error": {"message": "rate"}}, True, "rate-limit"),
        (400, {"error": {"code": 36003, "message": "bad ratio"}}, False, "media"),
    ],
)
def test_error_mapping(status: int, body: dict, fatal: bool, needle: str) -> None:
    with pytest.raises(PublishError) as exc:
        _adapter(Recorder(_reply(status, body))).publish("c1")
    assert exc.value.fatal is fatal
    assert needle in (str(exc.value) + exc.value.hint).lower()


def test_the_token_never_appears_in_an_adapter_error() -> None:
    body = {"error": {"code": 190, "message": "token SECRET is bad"}}
    with pytest.raises(PublishError) as exc:
        _adapter(Recorder(_reply(400, body))).publish("c1")
    assert "SECRET" not in str(exc.value)


def test_adapter_from_env_needs_a_token() -> None:
    with pytest.raises(ValueError, match="IG_ACCESS_TOKEN"):
        adapter_from_env({})


def test_adapter_from_env_needs_an_ig_user_id() -> None:
    with pytest.raises(ValueError, match="ig_user_id"):
        adapter_from_env({"IG_ACCESS_TOKEN": "x"})


def test_adapter_from_env_builds_an_adapter() -> None:
    assert adapter_from_env({"IG_ACCESS_TOKEN": "x", "SOCIAL_IG_USER_ID": "u"}).platform == "instagram"


def test_the_default_host_is_graph_instagram_com() -> None:
    # Business Login for Instagram (Instagram User tokens) uses graph.instagram.com, not graph.facebook.com.
    assert DEFAULT_HOST == "https://graph.instagram.com"
    transport = Recorder(_reply(200, {"id": "c1"}))
    adapter = InstagramAdapter(user_id="u", token="SECRET", transport=transport, sleep=lambda _seconds: None)
    adapter.create_container(Post(id="p1", media=["https://x.test/a.jpg"]))
    assert transport.requests[0].full_url.startswith("https://graph.instagram.com/v")


def test_social_graph_host_overrides_the_default_for_facebook_login() -> None:
    transport = Recorder(_reply(200, {"id": "c1"}))
    adapter = adapter_from_env({"IG_ACCESS_TOKEN": "x", "SOCIAL_IG_USER_ID": "u",
                                "SOCIAL_GRAPH_HOST": "https://graph.facebook.com"}, transport=transport)
    adapter.create_container(Post(id="p1", media=["https://x.test/a.jpg"]))
    assert transport.requests[0].full_url.startswith("https://graph.facebook.com/")


def test_adapter_from_env_prefers_the_secure_option_token() -> None:
    transport = Recorder(_reply(200, {"id": "c1"}))
    adapter = adapter_from_env({"CLAUDE_PLUGIN_OPTION_IG_ACCESS_TOKEN": "option-token",
                                "IG_ACCESS_TOKEN": "env-token", "SOCIAL_IG_USER_ID": "u"}, transport=transport)
    adapter.create_container(Post(id="p1", media=["https://x.test/a.jpg"]))
    assert transport.requests[0].get_header("Authorization") == "Bearer option-token"


def test_adapter_from_env_falls_back_to_the_env_token() -> None:
    transport = Recorder(_reply(200, {"id": "c1"}))
    adapter = adapter_from_env({"IG_ACCESS_TOKEN": "env-token", "SOCIAL_IG_USER_ID": "u"}, transport=transport)
    adapter.create_container(Post(id="p1", media=["https://x.test/a.jpg"]))
    assert transport.requests[0].get_header("Authorization") == "Bearer env-token"


def test_media_publish_is_never_retried_on_a_lost_reply() -> None:
    # A lost reply must not trigger a second media_publish, which would post a second time.
    transport = Recorder((0, b"lost reply"))
    with pytest.raises(PublishError) as exc:
        _adapter(transport).publish("c1")
    assert len(transport.requests) == 1  # tried exactly once
    assert exc.value.fatal and exc.value.unknown


def test_insights_requests_the_documented_metrics_and_parses_values() -> None:
    body = {"data": [{"name": "reach", "period": "lifetime", "values": [{"value": 120}]},
                     {"name": "likes", "period": "lifetime", "values": [{"value": 15}]}]}
    transport = Recorder(_reply(200, body))
    metrics = _adapter(transport).insights("179")
    assert metrics == {"reach": 120, "likes": 15}
    request = transport.requests[0]
    assert "179/insights" in request.full_url
    query = dict(urllib.parse.parse_qsl(request.full_url.split("?", 1)[1]))
    assert query["period"] == "lifetime"
    assert set(query["metric"].split(",")) == set(INSIGHT_METRICS)
