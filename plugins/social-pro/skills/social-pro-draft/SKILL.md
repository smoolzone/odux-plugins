---
name: social-pro-draft
description: Write an Instagram post in the user's voice and create it on ODUX Social (hosted), then send it for human approval. Use when the user asks to draft, write, schedule or queue an Instagram post with ODUX Social Pro.
---

# Drafting a post on ODUX Social

Everything here runs through the **odux-social** MCP server. Drafting is all Claude does: a human approves on the web
page, and the server publishes. **Never try to approve or publish a post yourself** — there is no tool for it.

## Voice

If the project has `<content_dir>/brand.md` (default `social/brand.md`), read it first for voice, banned words and
hashtags. If not, ask the user for their voice before drafting.

## Caption rules

- Write like the user: their phrasing, emoji and line breaks, not yours.
- Keep captions under Instagram's 2,200 characters.
- Never use a word from the banned list.
- Put hashtags at the end, using the brand's usual set plus a few that fit this post.
- Write alt text for every image: one or two sentences describing what is there, not marketing copy.

## Getting the media onto ODUX Social

The server fetches media from a public https URL, so a local file must be uploaded first:

1. Read the file and base64-encode it (`base64 -w0 photo.jpg`).
2. Call **`upload_media`** with `content_type` (`image/jpeg`, `image/png`, `image/webp` or `video/mp4`) and `data`. It
   checks the real bytes and returns `{ url }`.
3. Use that `url` in `create_post`.

If the user already has a public https URL, skip the upload.

## Create it (a draft)

Call **`create_post`** with:

- `kind`: `image`, `carousel`, `reel` or `story`
- `caption`, `alt_text`
- `media`: the hosted https URLs (2–10 for a carousel)
- `scheduled_at`: ISO 8601 with an offset, or null to publish as soon as it is approved

It returns `{ id, status: "draft" }`. A draft publishes nothing.

## Then ask a human

Call **`request_approval`** with the id. It moves the post to `pending_approval` and returns an `approvalUrl`; give
that link to the user and say plainly: **a human approves it there**, and the server publishes it afterwards. Use the
social-pro-approval skill for the wording.
