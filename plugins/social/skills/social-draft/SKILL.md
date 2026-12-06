---
name: social-draft
description: Write Instagram posts in the user's voice (from brand.md) and queue them for human approval. Use when the user asks to draft, write or queue an Instagram post.
---

# Drafting Instagram posts

Posts are written in the user's own voice and go into a queue. **A human approves every post** — never
approve or publish one yourself.

## Voice

Read `<content_dir>/brand.md` (default: `social/brand.md`) first. It holds the voice, banned words and
hashtags. If it does not exist, ask the user for their voice before drafting.

## Caption rules

- Write like the user: their phrasing, emoji and line breaks, not yours.
- Keep captions under Instagram's 2,200 characters.
- Never use a word from the banned list.
- Put hashtags at the end, using the brand's usual set plus a few that fit this post.

## Alt text

- Write alt text for every image: one or two sentences describing what is there, not marketing copy.

## Queueing

When the caption is ready, add it to the queue (never publish or approve):

```bash
python3 "${CLAUDE_PLUGIN_ROOT:-${SOCIAL_PLUGIN_ROOT}}"/scripts/social_cli.py add \
  --kind image \
  --caption "..." \
  --alt-text "..." \
  --media path/to/photo.jpg \
  --scheduled-at "2026-12-10T09:00:00+00:00"
```

- `--kind` is one of `image`, `carousel`, `reel`, `story`.
- `--media` paths are relative to the project, or `https` URLs (API mode).
- `--scheduled-at` is ISO 8601 with a UTC offset; omit it for an unscheduled post.
- A post starts as `draft`; only the human approves it.
