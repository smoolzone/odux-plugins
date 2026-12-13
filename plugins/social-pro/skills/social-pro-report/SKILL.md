---
name: social-pro-report
description: Summarise how the user's published Instagram posts are doing on ODUX Social (reach, likes, comments, saved, shares). Use when the user asks for a report, how posts performed, or insights.
---

# Reporting from ODUX Social

Use the **odux-social** MCP server; there is nothing to install and no local file to read.

## Steps

1. **`list_posts`** → keep the posts with `status: "published"` from the period the user cares about (default: the
   last 7 days, by `scheduledAt`/`updatedAt`). Insights are Instagram only for now, so a `platform: "tiktok"` post can
   be listed but not reported on.
2. For each Instagram post, **`get_insights`** with its id. It returns
   `{ postId, remoteId, metrics: { reach, likes, comments, saved, shares } }` — the media-insight metrics Instagram
   publishes today. A post published by hand (no `remoteId`) has no metrics; say so rather than inventing numbers.
3. Give a short summary: which post did best, total reach, and one thing to try next time. A few lines — don't paste
   every number unless the user asks.

## Notes

- **Insights are Instagram only for now.** If a published post's `platform` is `tiktok`, say ODUX Social does not read
  TikTok insights yet; never call `get_insights` on it and never invent numbers.
- If `get_insights` says the post has no published media yet, the post is not `published`: check `get_post`.
- Insights are Instagram's numbers, not estimates; report them as they come back, and say which period they cover.
- If a call fails because the Instagram token expired, tell the user to reconnect on the ODUX Social site; don't retry
  blindly.
