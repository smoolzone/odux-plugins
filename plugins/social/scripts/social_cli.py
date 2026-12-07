#!/usr/bin/env python3
"""Entry point for the social plug-in: argparse only; the work lives in the ``social`` package.

Commands: init, add, list, show, approve, unapprove, handoff, mark-posted, publish-due, report. Run ``python3 social_cli.py <command> --help``.
Only ``approve`` can move a post to ``approved``, and it always records ``by: "human"``. A human must confirm an
``approve`` or ``mark-posted``: on Claude Code the guard hook asks, and everywhere else the CLI asks (or pass
``--yes`` / set ``SOCIAL_NO_CONFIRM`` for a scripted run after a human has reviewed).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from social import handoff, models, publisher, queue_store, report, scaffold
from social.adapters import instagram

PROG = "social_cli.py"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=PROG, description="Manage a human-approved Instagram post queue.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create the content folder (brand.md, media/, queue.json)")

    p_add = sub.add_parser("add", help="add a draft post to the queue")
    p_add.add_argument("--kind", choices=sorted(models.KINDS), default="image", help="image, carousel, reel or story")
    p_add.add_argument("--caption", default="", help="the caption text")
    p_add.add_argument("--alt-text", default="", help="alt text for the image")
    p_add.add_argument("--media", nargs="*", default=[], help="local media paths or https URLs")
    p_add.add_argument("--scheduled-at", default="", help="ISO 8601 with a UTC offset, e.g. 2026-12-10T09:00:00+00:00")

    sub.add_parser("list", help="list the queue")

    p_show = sub.add_parser("show", help="show one post in full")
    p_show.add_argument("id")

    p_approve = sub.add_parser("approve", help="approve a draft post (a human must confirm)")
    p_approve.add_argument("id")
    p_approve.add_argument("--yes", action="store_true",
                           help="skip the confirmation prompt (only after you have reviewed the post)")

    p_unapprove = sub.add_parser("unapprove", help="send an approved post back to draft")
    p_unapprove.add_argument("id")

    p_handoff = sub.add_parser("handoff", help="copy the caption and open the media folder and Instagram")
    p_handoff.add_argument("id")
    p_handoff.add_argument("--dry-run", action="store_true", help="print what would happen; open nothing")

    p_mark = sub.add_parser("mark-posted", help="mark an approved post as published after you post it by hand")
    p_mark.add_argument("id")
    p_mark.add_argument("--url", default="", help="the URL of the published post")
    p_mark.add_argument("--yes", action="store_true",
                        help="skip the confirmation prompt (only after you have posted it yourself)")

    p_pub = sub.add_parser("publish-due", help="publish approved posts that are due, through Instagram's API")
    p_pub.add_argument("--dry-run", action="store_true", help="print what would happen; call nothing")
    p_pub.add_argument("--poll-timeout", type=float, default=publisher.DEFAULT_POLL_TIMEOUT,
                       help="seconds to wait for a container to be ready")
    p_pub.add_argument("--poll-interval", type=float, default=publisher.DEFAULT_POLL_INTERVAL,
                       help="seconds between container status checks")

    p_report = sub.add_parser("report", help="write a short insights report for recent published posts")
    p_report.add_argument("--days", type=int, default=7, help="how many days back to include (default 7)")
    return parser


def _load(root: Path) -> models.Queue:
    return queue_store.load(root / "queue.json")


def _find(queue: models.Queue, post_id: str) -> models.Post | None:
    return next((p for p in queue.posts if p.id == post_id), None)


def _confirmation_details(post: models.Post) -> str:
    when = post.scheduled_at or "not scheduled"
    caption = " ".join(post.caption.split())
    if len(caption) > 200:
        caption = caption[:197] + "..."
    return f'post {post.id} ({post.kind}) - caption: "{caption}" - scheduled for {when}'


def _human_confirmed(post: models.Post, args: argparse.Namespace, env: dict[str, str], verb: str) -> bool:
    """True when a human has confirmed an ``approve`` or ``mark-posted`` action.

    The confirmation comes from, in order: an explicit ``--yes``, the ``SOCIAL_NO_CONFIRM`` flag (scripted runs), the
    Claude Code approval-guard hook (which already asked the human), or an interactive prompt. Without any of those it
    fails closed: a model must not approve a post, or record one as posted, on its own.
    """
    if getattr(args, "yes", False) or env.get("SOCIAL_NO_CONFIRM"):
        return True
    if env.get("CLAUDE_PLUGIN_ROOT"):
        # The Claude Code hook (guard.py) already asked the human; do not ask twice.
        return True
    print(_confirmation_details(post))
    if not sys.stdin.isatty():
        print(f"{PROG}: refusing: a human must confirm this {verb.lower()}. Re-run with --yes after reviewing, "
              "or run it in a terminal and answer the prompt.", file=sys.stderr)
        return False
    try:
        answer = input(f"{verb} this post? [y/N] ").strip().lower()
    except EOFError:
        return False
    return answer in ("y", "yes")


def _init(root: Path) -> int:
    scaffold.init_content(root)
    print(f"created {root}/ with brand.md, media/ and queue.json")
    return 0


def _add(root: Path, args: argparse.Namespace) -> int:
    if not models.is_valid_scheduled_at(args.scheduled_at or ""):
        print(f"{PROG}: --scheduled-at must be ISO 8601 with a UTC offset, e.g. 2026-12-10T09:00:00+00:00",
              file=sys.stderr)
        return 2
    queue = _load(root)
    post = models.Post(
        id=models.new_post_id(),
        kind=args.kind,
        caption=args.caption or "",
        alt_text=args.alt_text or "",
        media=list(args.media or []),
        scheduled_at=args.scheduled_at or "",
    )
    queue.posts.append(post)
    queue_store.save(root / "queue.json", queue)
    print(f"added post {post.id} ({post.kind}) as draft")
    return 0


def _list(root: Path) -> int:
    queue = _load(root)
    if not queue.posts:
        print(f"no posts yet; add one with `{PROG} add`")
        return 0
    for post in queue.posts:
        caption = " ".join(post.caption.split())
        if len(caption) > 60:
            caption = caption[:57] + "..."
        when = post.scheduled_at or "-"
        notes = [n for n in (models.approval_note(post), models.handoff_note(post), models.published_note(post)) if n]
        suffix = f"  [{'; '.join(notes)}]" if notes else ""
        print(f"{post.id}  {post.status:<9}  {post.kind:<8}  {when}  {caption}{suffix}")
    return 0


def _show(root: Path, post_id: str) -> int:
    queue = _load(root)
    post = _find(queue, post_id)
    if post is None:
        print(f"{PROG}: no post with id {post_id}; run `{PROG} list` to see the ids", file=sys.stderr)
        return 2
    print(json.dumps(queue_store.post_to_dict(post), indent=2))
    note = models.approval_note(post)
    if note:
        print(f"{PROG}: warning: {note}; re-approve the post to fix it", file=sys.stderr)
    for note in (models.handoff_note(post), models.published_note(post)):
        if note:
            print(f"{PROG}: {note}", file=sys.stderr)
    return 0


def _move(root: Path, post_id: str, target: models.Status, verb: str) -> int:
    queue = _load(root)
    post = _find(queue, post_id)
    if post is None:
        print(f"{PROG}: no post with id {post_id}; run `{PROG} list` to see the ids", file=sys.stderr)
        return 2
    models.apply_transition(post, target, by="human")
    queue_store.save(root / "queue.json", queue)
    print(f"{verb} post {post.id} ({post.kind})")
    return 0


def _approve(root: Path, args: argparse.Namespace, env: dict[str, str]) -> int:
    """Approve a draft post after a human confirms. On Claude the hook asks; elsewhere the CLI asks."""
    queue = _load(root)
    post = _find(queue, args.id)
    if post is None:
        print(f"{PROG}: no post with id {args.id}; run `{PROG} list` to see the ids", file=sys.stderr)
        return 2
    if not _human_confirmed(post, args, env, "Approve"):
        return 2
    return _move(root, args.id, models.Status.APPROVED, "approved")


def _require_handoff_ready(post: models.Post) -> str | None:
    """The reason a post cannot be handed off, or None when it is approved with a valid approval."""
    if post.status != models.Status.APPROVED.value:
        return f"post {post.id} is {post.status}, not approved; a human must approve it first"
    if not models.is_approval_valid(post):
        return f"post {post.id}: approval void, content changed; unapprove and re-approve it"
    return None


def _handoff(root: Path, post_id: str, dry_run: bool) -> int:
    queue = _load(root)
    post = _find(queue, post_id)
    if post is None:
        print(f"{PROG}: no post with id {post_id}; run `{PROG} list` to see the ids", file=sys.stderr)
        return 2
    reason = _require_handoff_ready(post)
    if reason:
        print(f"{PROG}: {reason}", file=sys.stderr)
        return 2

    folder = handoff.media_folder(root, post.media)
    if dry_run:
        print("would copy the caption to the clipboard")
        if folder:
            print(f"would open {folder}")
        print(f"would open {handoff.INSTAGRAM_URL}")
        print("caption:")
        print(post.caption)
    else:
        tool = handoff.copy_to_clipboard(post.caption)
        if tool:
            print(f"caption copied to the clipboard ({tool})")
        else:
            print("caption (copy it yourself):")
            print(post.caption)
        if folder and handoff.open_target(str(folder)):
            print(f"opened {folder}")
        if handoff.open_target(handoff.INSTAGRAM_URL):
            print(f"opened {handoff.INSTAGRAM_URL}")
        post.handed_off_at = models.now_iso()  # so Phase 3's publish-due skips this post
        queue_store.save(root / "queue.json", queue)

    print()
    print("Next steps:")
    print("1. In Instagram, create a new post and choose the media from the folder.")
    print("2. Paste the caption and post it.")
    print(f"3. When it is live, run: {PROG} mark-posted {post.id} --url <the post url>")
    return 0


def _mark_posted(root: Path, args: argparse.Namespace, env: dict[str, str]) -> int:
    queue = _load(root)
    post = _find(queue, args.id)
    if post is None:
        print(f"{PROG}: no post with id {args.id}; run `{PROG} list` to see the ids", file=sys.stderr)
        return 2
    reason = _require_handoff_ready(post)
    if reason:
        print(f"{PROG}: {reason}", file=sys.stderr)
        return 2
    if not _human_confirmed(post, args, env, "Mark posted"):
        return 2
    # The transition table has no approved -> published, so record the move through publishing.
    models.apply_transition(post, models.Status.PUBLISHING, by="human")
    models.apply_transition(post, models.Status.PUBLISHED, by="human")
    if args.url:
        post.remote_id = args.url
    queue_store.save(root / "queue.json", queue)
    print(f"marked {post.id} as published" + (f" ({args.url})" if args.url else ""))
    return 0


def _publish_due(root: Path, args: argparse.Namespace, env: dict[str, str]) -> int:
    queue_path = root / "queue.json"
    if args.dry_run:  # dry-run calls nothing, so it needs no token and no account
        publisher.run(queue_path, None, dry_run=True,
                      poll_timeout=args.poll_timeout, poll_interval=args.poll_interval)
        return 0
    try:
        adapter = instagram.adapter_from_env(env)
    except ValueError as exc:
        print(f"{PROG}: {exc}", file=sys.stderr)
        return 2
    outcome = publisher.run(queue_path, adapter, dry_run=False,
                            poll_timeout=args.poll_timeout, poll_interval=args.poll_interval)
    published = f": {', '.join(outcome.published)}" if outcome.published else ""
    print(f"published {len(outcome.published)}{published}")
    if outcome.failed:
        print(f"failed: {', '.join(outcome.failed)}", file=sys.stderr)
    if outcome.stopped:
        print(f"stopped: {outcome.stopped}", file=sys.stderr)
    # A failure or a stop is not success: exit non-zero so a cron job notices instead of staying green.
    return 1 if (outcome.failed or outcome.stopped) else 0


def _report(root: Path, args: argparse.Namespace, env: dict[str, str]) -> int:
    try:
        adapter = instagram.adapter_from_env(env)
    except ValueError as exc:
        print(f"{PROG}: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {report.run(root, adapter, days=args.days)}")
    return 0


def main(argv: list[str] | None = None, *, cwd: str | Path | None = None,
         env: dict[str, str] | None = None) -> int:
    """Parse arguments and dispatch to a command, resolving the content folder from ``cwd`` and ``env``."""
    args = _build_parser().parse_args(argv)
    env = os.environ if env is None else env
    root = queue_store.content_dir(cwd, env)
    try:
        if args.command == "init":
            return _init(root)
        if args.command == "add":
            return _add(root, args)
        if args.command == "list":
            return _list(root)
        if args.command == "show":
            return _show(root, args.id)
        if args.command == "approve":
            return _approve(root, args, env)
        if args.command == "unapprove":
            return _move(root, args.id, models.Status.DRAFT, "sent back to draft")
        if args.command == "handoff":
            return _handoff(root, args.id, args.dry_run)
        if args.command == "mark-posted":
            return _mark_posted(root, args, env)
        if args.command == "publish-due":
            return _publish_due(root, args, env)
        if args.command == "report":
            return _report(root, args, env)
    except queue_store.QueueError as exc:
        print(f"{PROG}: {exc}", file=sys.stderr)
        return 2
    except models.TransitionError as exc:
        print(f"{PROG}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
