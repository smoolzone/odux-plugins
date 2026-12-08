"""A tiny JSON HTTP client over urllib: retries transient failures with backoff and never leaks the token.

The access token travels in the ``Authorization: Bearer`` header, never in the URL. Every error message is
redacted, so the token can never be printed, logged or put in an exception. Tests inject a ``transport`` so
nothing hits the network.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, Optional

DEFAULT_RETRIES = 3
DEFAULT_BACKOFF = 0.5
DEFAULT_TIMEOUT = 30.0

# A transport takes a prepared request and a timeout and returns (http_status, body_bytes). Status 0 means the
# request could not be made at all (a network error).
Transport = Callable[[urllib.request.Request, float], "tuple[int, bytes]"]


class HttpError(Exception):
    """An HTTP request failed. ``status`` is the HTTP code (0 for a network error); ``code``/``subcode`` are Meta's."""

    def __init__(self, message: str, *, status: int = 0, code: int = 0, subcode: int = 0) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.subcode = subcode


def redact(text: str, secret: str) -> str:
    """``text`` with every occurrence of ``secret`` replaced by ``***`` (a no-op when ``secret`` is empty)."""
    return text.replace(secret, "***") if secret else text


def request_json(
    url: str,
    *,
    method: str = "GET",
    params: Optional[dict] = None,
    form: Optional[dict] = None,
    token: str = "",
    transport: Optional[Transport] = None,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
    sleep: Callable[[float], None] = time.sleep,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict:
    """Send a request and return the JSON reply, retrying 429/5xx/network errors with exponential backoff."""
    request = _build(url, method, params, form, token)
    run = transport or _default_transport
    attempt = 0
    while True:
        status, raw = run(request, timeout)
        if 200 <= status < 300:
            text = raw.decode("utf-8") if raw else ""
            return json.loads(text) if text.strip() else {}
        if _transient(status) and attempt < retries:
            attempt += 1
            sleep(backoff * (2 ** (attempt - 1)))
            continue
        raise _http_error(status, raw, token)


def _build(url: str, method: str, params: Optional[dict], form: Optional[dict], token: str) -> urllib.request.Request:
    query = dict(params or {})
    full = url + ("?" + urllib.parse.urlencode(query) if query else "")
    data = None
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"  # the token never goes in the URL
    if form is not None:
        data = urllib.parse.urlencode(form).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    return urllib.request.Request(full, data=data, headers=headers, method=method)


def _transient(status: int) -> bool:
    return status == 0 or status == 429 or 500 <= status < 600


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: the bearer token must not be forwarded to another host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102 - keep the signature
        return None


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirect)


def _default_transport(request: urllib.request.Request, timeout: float) -> "tuple[int, bytes]":
    try:
        with _NO_REDIRECT_OPENER.open(request, timeout=timeout) as response:  # noqa: S310 - http(s) only
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except (urllib.error.URLError, OSError) as exc:
        return 0, str(exc).encode("utf-8")


def _http_error(status: int, raw: bytes, token: str) -> HttpError:
    error = _error_object(raw)
    message = str(error.get("message", "")).strip() or (raw.decode("utf-8", "replace")[:300] if raw else "no body")
    kind = "network error" if status == 0 else f"HTTP {status}"
    return HttpError(
        redact(f"{kind}: {message}", token),
        status=status,
        code=_as_int(error.get("code")),
        subcode=_as_int(error.get("error_subcode")),
    )


def _error_object(raw: bytes) -> dict:
    try:
        parsed = json.loads(raw.decode("utf-8")) if raw else {}
    except ValueError:
        return {}
    error = parsed.get("error") if isinstance(parsed, dict) else None
    return error if isinstance(error, dict) else {}


def _as_int(value: object) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0
