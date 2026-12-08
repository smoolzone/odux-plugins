"""The Instagram Graph API adapter: create container, poll status, publish, and the publishing limit.

Only Graph API calls live here. Endpoints, container status values, the publishing-limit shape and the error
codes are from:
* https://developers.facebook.com/docs/instagram-platform/content-publishing
* https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit.md
* https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/error-codes.md
"""

from __future__ import annotations

import time
from typing import Callable, Optional

from social import http, models
from social.adapters.base import INSIGHT_METRICS, Limit, PublishError
from social.models import Post

# This plug-in uses Business Login for Instagram (Instagram User tokens), whose host is graph.instagram.com. A
# Facebook-Login app uses graph.facebook.com; SOCIAL_GRAPH_HOST overrides the host for those setups. See the
# "Host URL" rows at:
# * https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit.md
# * https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-media/insights
DEFAULT_HOST = "https://graph.instagram.com"

# Meta error codes/subcodes (from the error-codes reference above) mapped to what the user should do.
_MEDIA_CODES = {36000, 36001, 36003, 36004}
_MEDIA_SUBCODES = {2207004, 2207005, 2207009, 2207010, 2207023, 2207028}
_RATE_CODES = {4, 17, 32, 613}
_SPAM_SUBCODE = 2207051


class InstagramAdapter:
    """Publishes to an Instagram professional account through the Graph API."""

    platform = "instagram"

    def __init__(
        self,
        *,
        user_id: str,
        token: str,
        version: str = models.GRAPH_API_VERSION,
        host: str = DEFAULT_HOST,
        transport: Optional[http.Transport] = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._user_id = user_id
        self._token = token
        self._base = f"{host}/{version}"
        self._transport = transport
        self._sleep = sleep

    def create_container(self, post: Post) -> str:
        """Create a media container (carousel: children first). Raises PublishError on bad media."""
        if post.kind == "story":
            raise PublishError("stories are not in Instagram's content-publishing API",
                               hint="use handoff mode for stories", fatal=False)
        if post.kind == "carousel":
            return self._create_carousel(post)
        return self._create_single(post)

    def container_status(self, container_id: str) -> str:
        """The container's status_code: FINISHED, IN_PROGRESS, ERROR, EXPIRED or PUBLISHED."""
        reply = self._call("GET", container_id, params={"fields": "status_code"})
        return str(reply.get("status_code", ""))

    def publish(self, container_id: str) -> str:
        """Publish a finished container and return the media id.

        Never retried: if the publish succeeded but the reply was lost, a retry would post a second time.
        """
        reply = self._call("POST", f"{self._user_id}/media_publish", form={"creation_id": container_id}, retries=0)
        media_id = reply.get("id")
        if not media_id:
            raise PublishError("media_publish returned no media id", hint="run publish-due again", fatal=True,
                               unknown=True)
        return str(media_id)

    def publishing_limit(self) -> Limit:
        """The account's used/total quota, read now (never hard-coded)."""
        reply = self._call("GET", f"{self._user_id}/content_publishing_limit", params={"fields": "quota_usage,config"})
        data = reply.get("data") or [{}]
        entry = data[0] if data else {}
        config = entry.get("config") or {}
        return Limit(used=_as_int(entry.get("quota_usage")), total=_as_int(config.get("quota_total")))

    def insights(self, media_id: str) -> dict:
        """The documented media-insight metrics for a published media id (reach, likes, comments, saved, shares)."""
        reply = self._call("GET", f"{media_id}/insights",
                           params={"metric": ",".join(INSIGHT_METRICS), "period": "lifetime"})
        metrics = {}
        for item in reply.get("data") or []:
            values = item.get("values") or []
            if item.get("name") and values:
                metrics[str(item["name"])] = _as_int(values[0].get("value"))
        return metrics

    def _create_single(self, post: Post) -> str:
        url = _public_url(post, 0)
        form = {"caption": post.caption}
        if post.kind == "reel":
            form["media_type"] = "REELS"
            form["video_url"] = url
        else:
            form["image_url"] = url
            if post.alt_text:
                form["alt_text"] = post.alt_text
        return _container_id(self._call("POST", f"{self._user_id}/media", form=form))

    def _create_carousel(self, post: Post) -> str:
        if not 2 <= len(post.media) <= 10:
            raise PublishError(f"post {post.id}: a carousel needs 2 to 10 media items",
                               hint="add or remove media", fatal=False)
        # Alt text is not settable on carousel children through the Graph API, so children carry image_url only.
        children = [
            _container_id(self._call("POST", f"{self._user_id}/media",
                                     form={"image_url": _public_url(post, i), "is_carousel_item": "true"}))
            for i in range(len(post.media))
        ]
        form = {"media_type": "CAROUSEL", "children": ",".join(children), "caption": post.caption}
        return _container_id(self._call("POST", f"{self._user_id}/media", form=form))

    def _call(self, method: str, path: str, *, params: Optional[dict] = None, form: Optional[dict] = None,
              retries: int = http.DEFAULT_RETRIES) -> dict:
        try:
            return http.request_json(f"{self._base}/{path}", method=method, params=params, form=form,
                                     token=self._token, transport=self._transport, sleep=self._sleep,
                                     retries=retries)
        except http.HttpError as exc:
            raise _to_publish_error(exc) from exc


def _public_url(post: Post, index: int) -> str:
    if index >= len(post.media):
        raise PublishError(f"post {post.id} has no media at position {index}", hint="add media", fatal=False)
    url = post.media[index]
    if not url.startswith("https://"):
        raise PublishError(f"post {post.id}: media must be a public https URL in API mode, but {url!r} is not",
                           hint="host the media at a public https URL, or use handoff mode for local files",
                           fatal=False)
    return url


def _container_id(reply: dict) -> str:
    container_id = reply.get("id")
    if not container_id:
        raise PublishError("Instagram returned no container id", hint="try again", fatal=False)
    return str(container_id)


def _to_publish_error(exc: http.HttpError) -> PublishError:
    """Map a Graph API error to a PublishError that tells the user what to do."""
    if exc.status == 0 or exc.status >= 500:
        return PublishError(
            f"could not confirm the Instagram request: {exc}",
            hint="the post may or may not have gone out; run publish-due again and it will check before publishing",
            fatal=True, unknown=True)
    if exc.code == 190 or exc.status == 401:
        return PublishError("the Instagram access token is missing, expired or invalid",
                            hint="refresh the long-lived token and update IG_ACCESS_TOKEN (tokens last 60 days)",
                            fatal=True)
    if exc.code in (10, 200) or exc.status == 403:
        return PublishError("the app lacks permission to publish",
                            hint="add instagram_business_content_publish and re-authorize the account", fatal=True)
    if exc.code == 4 and exc.subcode == _SPAM_SUBCODE:
        # Meta's error table: code 4 / subcode 2207051 means the publishing action is suspected to be spam. It is not
        # a rate limit: retrying on every scheduled run would keep hitting a flagged account, so fail the post and
        # let a person look at it before it is approved again.
        return PublishError("Instagram restricted this post as suspected spam",
                            hint="review the post, change it, and approve it again later", fatal=False)
    if exc.status == 429 or exc.code in _RATE_CODES:
        return PublishError("Instagram is rate-limiting this account",
                            hint="wait and run publish-due again", fatal=True)
    if exc.code == 9:
        return PublishError("the account reached its daily publishing limit", hint="try again tomorrow", fatal=True)
    if exc.code == 25:
        return PublishError("the Instagram account is restricted",
                            hint="sign in to Instagram and resolve any account restrictions", fatal=True)
    if exc.code in _MEDIA_CODES or exc.subcode in _MEDIA_SUBCODES:
        return PublishError(f"Instagram rejected the media: {exc}",
                            hint="use a public https JPEG, aspect ratio 4:5 to 1.91:1, under 8 MiB, "
                                 "caption under 2,200 characters; or use handoff mode", fatal=False)
    return PublishError(f"publishing failed: {exc}", hint="check the post's media and caption, then try again",
                        fatal=False)


def _as_int(value: object) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0



def adapter_from_env(env: dict, *, transport: Optional[http.Transport] = None) -> InstagramAdapter:
    """Build an adapter from the environment; raises ``ValueError`` (never showing the token) on a missing setting."""
    token = env.get("IG_ACCESS_TOKEN", "")
    if not token:
        raise ValueError("set IG_ACCESS_TOKEN (the Instagram access token) in the environment")
    user_id = env.get("CLAUDE_PLUGIN_OPTION_IG_USER_ID") or env.get("SOCIAL_IG_USER_ID") or ""
    if not user_id:
        raise ValueError("API mode needs ig_user_id (set it with /plugin configure); "
                         "use handoff mode if you only post by hand")
    version = (env.get("CLAUDE_PLUGIN_OPTION_GRAPH_API_VERSION") or env.get("SOCIAL_GRAPH_API_VERSION")
               or models.GRAPH_API_VERSION)
    host = env.get("SOCIAL_GRAPH_HOST") or DEFAULT_HOST
    return InstagramAdapter(user_id=user_id, token=token, version=version, host=host, transport=transport)

