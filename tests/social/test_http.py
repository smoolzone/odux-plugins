"""The HTTP wrapper: JSON, retries with backoff, and redaction of the token."""

from __future__ import annotations

import json

import pytest

from social import http


def _reply(status: int, body: object) -> tuple[int, bytes]:
    return status, json.dumps(body).encode() if isinstance(body, dict) else body


class Recorder:
    """A fake transport that returns queued replies and records the requests."""

    def __init__(self, *replies: tuple[int, bytes]) -> None:
        self.replies = list(replies)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        return self.replies.pop(0)


def test_sends_the_token_in_the_authorization_header_not_the_url() -> None:
    transport = Recorder(_reply(200, {"id": "1"}))
    assert http.request_json("https://x.test/media", token="SECRET", transport=transport) == {"id": "1"}
    (request,) = transport.requests
    assert request.method == "GET"
    assert request.get_header("Authorization") == "Bearer SECRET"
    assert "SECRET" not in request.full_url  # the token never appears in the URL


def test_retries_transient_errors_with_backoff() -> None:
    sleeps: list[float] = []
    transport = Recorder(_reply(503, {}), _reply(200, {"ok": True}))
    assert http.request_json("https://x.test/", transport=transport, sleep=sleeps.append, backoff=0.5) == {"ok": True}
    assert sleeps == [0.5]


def test_gives_up_after_the_retry_limit() -> None:
    sleeps: list[float] = []
    transport = Recorder(_reply(500, {}), _reply(500, {}), _reply(500, {}), _reply(500, {}))
    with pytest.raises(http.HttpError):
        http.request_json("https://x.test/", transport=transport, retries=3, sleep=sleeps.append)
    assert len(sleeps) == 3


def test_a_4xx_is_not_retried_and_records_the_error_code() -> None:
    sleeps: list[float] = []
    transport = Recorder(_reply(400, {"error": {"message": "boom", "code": 190, "error_subcode": 460}}))
    with pytest.raises(http.HttpError) as exc:
        http.request_json("https://x.test/", transport=transport, sleep=sleeps.append)
    assert sleeps == []
    assert (exc.value.status, exc.value.code, exc.value.subcode) == (400, 190, 460)
    assert "boom" in str(exc.value)


def test_the_token_is_never_in_an_error_message() -> None:
    transport = Recorder(_reply(400, {"error": {"message": "bad token SECRET", "code": 190}}))
    with pytest.raises(http.HttpError) as exc:
        http.request_json("https://x.test/", token="SECRET", transport=transport)
    assert "SECRET" not in str(exc.value)
    assert "***" in str(exc.value)


def test_a_network_error_is_transient() -> None:
    sleeps: list[float] = []
    transport = Recorder((0, b"connection refused"), _reply(200, {"ok": True}))
    assert http.request_json("https://x.test/", transport=transport, sleep=sleeps.append) == {"ok": True}
    assert sleeps == [http.DEFAULT_BACKOFF]
