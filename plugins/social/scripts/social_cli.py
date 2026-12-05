#!/usr/bin/env python3
"""Entry point for the social plug-in: argparse only; the work lives in the ``social`` package.

Commands: init, add, list, show, approve, unapprove. Run ``python3 social_cli.py <command> --help``.
Only ``approve`` can move a post to ``approved``, and it always records ``by: "human"``; the approval
guard hook asks the user to confirm before Claude Code may run it.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from social import models, queue_store

PROG = "social_cli.py"

BRAND_TEMPLATE = """# Brand voice

(Describe how you sound. Claude reads this to write captions in your voice.)

## Voice

- Write like this: ...

## Banned words and phrases

- ...

## Hashtags

- #...

## Alt-text style

- Describe the image plainly, one or two sentences, no marketing copy.
"""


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

    p_unapprove = sub.add_parser("unapprove", help="send an approved post back to draft")
    p_unapprove.add_argument("id")
    return parser


def _load(root: Path) -> models.Queue:
    return queue_store.load(root / "queue.json")


def _find(queue: models.Queue, post_id: str) -> models.Post | None:
    return next((p for p in queue.posts if p.id == post_id), None)


def _init(root: Path) -> int:
    root.mkdir(parents=True, exist_ok=True)
    (root / "media").mkdir(exist_ok=True)
    brand = root / "brand.md"
    if not brand.exists():
        brand.write_text(BRAND_TEMPLATE, encoding="utf-8")
    queue_file = root / "queue.json"
    if not queue_file.exists():
        queue_store.save(queue_file, models.Queue())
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
        note = models.approval_note(post)
        suffix = f"  [{note}]" if note else ""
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


def main(argv: list[str] | None = None, *, cwd: str | Path | None = None,
         env: dict[str, str] | None = None) -> int:
    """Parse arguments and dispatch to a command, resolving the content folder from ``cwd`` and ``env``."""
    args = _build_parser().parse_args(argv)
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
            return _move(root, args.id, models.Status.APPROVED, "approved")
        if args.command == "unapprove":
            return _move(root, args.id, models.Status.DRAFT, "sent back to draft")
    except queue_store.QueueError as exc:
        print(f"{PROG}: {exc}", file=sys.stderr)
        return 2
    except models.TransitionError as exc:
        print(f"{PROG}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
