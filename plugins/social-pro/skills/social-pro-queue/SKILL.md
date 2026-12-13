---
name: social-pro-queue
description: Show and manage the user's ODUX Social posts on the hosted service (list, read, edit a draft, cancel, publishing limit). Use when the user asks what is queued, scheduled, or wants to change or withdraw a post.
---

# The queue on ODUX Social

All of this goes through the **odux-social** MCP server. There is no tool that approves or publishes: that is the
human's job on the approval page.

## What is there

- **`list_posts`** → the user's posts (id, platform, origin, status, kind, caption, scheduledAt).
- **`get_post`** → one post in full: caption, media, `platform`, `origin`, `approvalValid`, any error, `remoteId` once
  published.

`platform` is `instagram` or `tiktok`. `origin` is `person` when the person drafted it, or `autopilot` when the weekly
autopilot did. Statuses: `draft` → `pending_approval` → `approved` → `publishing` → `published`, or `failed`.

## A TikTok post's settings

`get_post` on an **approved** TikTok post also returns a `tiktok` object — the choices the person made when they
approved:

- `account` — the TikTok account the video is posted as (its nickname).
- `whoCanSee` — the privacy choice: "Everyone", "Friends", "Followers" or "Only me".
- `allowComment`, `allowDuet`, `allowStitch` — what viewers are allowed to do with the video.
- `label` — the commercial disclosure TikTok will put on the video, as a sentence: "Your video will be labeled as
  'Promotional content'" or "… 'Paid partnership'", or empty when there is none.

Those are the person's choices. Only the person changes them, on the approval page — there is no tool for them, and
`update_post` does not touch them. An Instagram post has no `tiktok` object.

## Changing a draft

- **`update_post`** edits a **draft only**. Once a post is `pending_approval` it belongs to the reviewer, and once it is
  `approved` it is locked; to change it the human sends it back to draft on the approval page first.
- **`cancel_post`** withdraws a post that is `pending_approval` or `approved`, back to `draft`. A post already
  `publishing` or `published` cannot be pulled back — tell the user that plainly.

## How much room is left

- **`publishing_limit`** reads Instagram's content-publishing limit now: `{ used, total, remaining }`. When `remaining`
  is 0, the server will not publish until the quota resets; say so instead of promising a publish time.

## Show it

Present the queue as a short table (id, platform, origin, status, when), and mark the `autopilot` ones so it is clear
which posts the person did not write. Do not paste whole captions unless the user asks for one post. If a post is
`failed` or shows an `error`, read it back to the user and suggest the fix (usually media or a reconnect).
