---
name: social-pro-draft
description: Write an Instagram or TikTok post in the user's voice and create it on ODUX Social (hosted), then send it for human approval. Use when the user asks to draft, write, schedule or queue an Instagram or TikTok post with ODUX Social.
---

# Drafting a post on ODUX Social

Everything here runs through the **odux-social** MCP server. Drafting is all Claude does: a human approves on the web
page, and the server publishes. **Never try to approve or publish a post yourself** — there is no tool for it.

## Which platform

If the user did not say where the post goes, ask before drafting: **Instagram**, **TikTok**, or **both**. "Both" means
two separate posts — one draft per platform, each approved on its own. Never send one draft to both platforms.

## Voice

If the project has `social/brand.md`, read it first for voice, banned words and hashtags. If not, ask the user for
their voice before drafting.

## Caption rules

- Write like the user: their phrasing, emoji and line breaks, not yours.
- Keep captions at most 2,200 characters — Instagram's limit, and TikTok's title limit too.
- Never use a word from the banned list.
- Put hashtags at the end, using the brand's usual set plus a few that fit this post.
- Write alt text for every image: one or two sentences describing what is there, not marketing copy.

## Getting the media onto ODUX Social

The server fetches media from a public https URL, so a file on their computer must be uploaded first.

**A video, or any file bigger than a small image — `create_upload_link`.** It returns `upload_url`, `expires_at`, a
ready `curl` command, and the caps (`max_video`, `max_image`). Run that command with the file's path:

```bash
curl --fail-with-body --upload-file <path> "<upload_url>"
```

It prints JSON with the hosted `url`; that is what `create_post` takes. The link works **once**, for **an hour** — if
it expired, call `create_upload_link` again. Without a shell, give the person `upload_url`, let them pick the file, and
find it afterwards with `list_media`.

**A small image — `upload_media`.** Call it with `content_type` (`image/jpeg`, `image/png`, `image/webp`) and `data`
(base64). It checks the real bytes and returns `{ url }`. Base64 is for small images only; it is not the way to send a
video.

If the user already has a public https URL for an **Instagram** post, skip the upload. A TikTok video must always be
uploaded to ODUX Social first: the server refuses any other URL for TikTok.

**Caps:** images up to **8 MB**; videos up to the `max_video` that `create_upload_link` returns (**100 MB** by
default). If the file is bigger, say so plainly and stop — do not promise that it will go through.

**Making the video** — a reel, a slideshow, clips joined, animated text — is the **social-pro-video** skill: it builds
and checks the file on their computer, then hands the hosted URL back here for the post.

**After any upload, call `label_media`** with the hosted `url` and a `note`: one or two plain sentences about what the
file actually shows, only what you can see (no guessed names or places). The autopilot's caption writer cannot see the
media — the note is how it knows what is in the picture.

## Create it (a draft)

An **Instagram** post: call **`create_post`** with

- `platform`: `instagram` (or leave it out — that is the default)
- `kind`: `image`, `carousel`, `reel` or `story`
- `caption`, `alt_text`
- `media`: the hosted https URLs (2–10 for a carousel)
- `scheduled_at`: ISO 8601 with an offset, or null to publish as soon as it is approved

A **TikTok** post is exactly **one video**:

1. Upload it with **`create_upload_link`** — an MP4; vertical 9:16 is recommended (social-pro-video makes one).
2. Call **`create_post`** with:
   - `platform`: `tiktok`
   - `kind`: `reel` — the only kind a TikTok post accepts
   - `media`: that one video's ODUX Social URL
   - `caption`: at most 2,200 characters, hashtags at the end
   - `scheduled_at`: as above

Do **not** ask the user about — and do not try to set — who can see the TikTok video, comments, Duet, Stitch, or the
brand disclosure. TikTok requires the person to choose those on the approval page; Claude creates the content only.

It returns `{ id, status: "draft" }`. A draft publishes nothing.

## Then ask a human

Call **`request_approval`** with the id. It moves the post to `pending_approval` and returns an `approvalUrl`; give
that link to the user and say plainly: **a human approves it there**, and the server publishes it afterwards. Use the
social-pro-approval skill for the wording.
