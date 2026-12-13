---
name: social-pro-autopilot
description: Set up and run the ODUX Social autopilot — every week it drafts the coming week's posts in the brand voice from the media library, sends them for approval and emails the person. Use when the person says "post for me every week", "autopilot", "automate my posts", or asks to turn it on, change it or turn it off.
---

# The weekly autopilot

Every week, at the draft day and time the person chose, **the ODUX Social service** drafts the coming week's posts from
their brand voice, their themes and the unused items in their media library, schedules each one, sends it for approval
and emails them. **Nothing is posted without a person approving it.**

Two things to say early, and accurately:

- **The captions are written by ODUX Social's own AI model, not by Claude.** Claude sets the autopilot up, writes the
  brand voice with the person, labels their media, and can trigger a run — it does not write the weekly captions.
- **Approving is the person's.** There is no tool that approves, and the autopilot does not approve its own drafts.

## 1. Look before you touch anything

Call **`get_autopilot`** first. It returns:

- `enabled`, `ready`, and `notReady` (what is missing, in the server's words);
- `settings`: `brand_voice`, `language`, `platforms`, `days`, `time`, `time_zone`, `themes`, `draft_day`, `draft_time`;
- `nextDraft`: when the next weekly run is due (`at`, and `local` in their zone), or `null` when it is off;
- `lastRun`: when it last ran, whether it was manual, and how many posts it created;
- `library`: `unusedJpegImages`, `unusedVideos`, `unusedOtherImages`;
- `server`: `drafts` (the server has an AI model), `model`, `emails` (it can send email);
- `page`: `https://social.odux.io/autopilot`, where the person turns it on and off.

Then tell them, plainly, **what is set and what is missing**. The stored defaults are English, Instagram only,
Tuesday and Friday at 18:00 in `Europe/Lisbon`, drafting on Sunday at 10:00 — those are placeholders, not their
choices, so confirm each one instead of repeating them back as if they were decided.

If `server.drafts` is `false`, say the server has no AI model configured and the autopilot cannot draft yet; nothing you
can set will fix that. If `server.emails` is `false`, say no weekly email will arrive, and the approval page is the only
place they will see drafts.

## 2. The brand voice — written with them, shown in full, saved on agreement

The brand voice is the only thing the caption writer knows about how they sound, and it cannot see their feed. Build it
from what the person tells you and from their own words in recent posts: `list_posts`, then read the `caption` of the
last several (skip `origin: "autopilot"` ones if they were not written by the person).

Write it **under 4,000 characters** and show the **whole text** before saving. Cover:

- **tone** — how it sounds (warm, dry, direct…), and a sentence on what it must never sound like;
- **words to use** — their phrases, product names spelled their way, emoji habits;
- **words to avoid** — the banned list, clichés, anything they said they hate;
- **facts the captions may mention** — only true, given facts (what the product is, where they are, opening hours).
  Never invent a claim, a date, a price or a testimonial.

Save it with **`set_autopilot`** `brand_voice` **only after they agree** to the text they were shown. If they want
changes, edit and show it again.

## 3. The settings — ask, one at a time

Ask these conversationally, not as a form dump, and take what they say:

| Setting | What it is | Notes |
|---|---|---|
| `language` | the language captions are written in | free text ("English", "Portuguese"); 40 characters |
| `platforms` | `["instagram"]`, `["tiktok"]` or both | at least one; TikTok needs a connected TikTok account and a video per post |
| `days` | posting days: `sun` … `sat` | at least one |
| `time` | posting time, `HH:MM` 24-hour | in their time zone |
| `time_zone` | IANA name, e.g. `Europe/Lisbon` | ask where they post from; never guess a zone |
| `themes` | what posts are about, used in turn | up to 20, each up to 200 characters; may be empty |
| `draft_day`, `draft_time` | when the week's drafts are written | default `sun` / `10:00`; a few days before the first posting day is sensible |

Save with **`set_autopilot`**, sending only what they decided. It returns the same shape as `get_autopilot`, so read the
settings back to confirm.

**Turn it on only when the person says to**: `enabled: true`. The server refuses to turn it on without a brand voice
(`cannot turn the autopilot on yet: write the brand voice first`). Turning it off is `enabled: false` — and they can also
do it themselves on the page.

## 4. The media library — what the weekly drafts draw from

Each weekly draft uses **one** item from the library: the **oldest unused** one first. "Unused" means no post — draft,
approved or published — points at it yet, so every item is spent once.

Report the counts from `get_autopilot`: `unusedJpegImages` and `unusedVideos` are what the autopilot can use. Mention
`unusedOtherImages` (PNG, WebP) explicitly as **not usable**: Instagram's API takes JPEG or MP4, so the autopilot skips
PNG and WebP. Ask for JPEG photos and MP4 videos.

- **How many?** Work it out with them: one item per posting slot. With both platforms on, a **video** fills a slot on
  both (an Instagram reel and a TikTok post, each with its own caption); a JPEG fills only the Instagram post, and that
  slot's TikTok post is skipped with a warning. Two slots a week for three weeks is six items. Say the number; "a few
  weeks ahead" is what they are aiming for.
- **Upload** each file with **`create_upload_link`** (one link per file: `curl --fail-with-body --upload-file <file>
  "<upload_url>"`, or give them `upload_url` to open) or point them at `https://social.odux.io/media`.
- **Look at each file before uploading it.** Open the image or a frame of the video and check it is what they think it is
  — not a screenshot, not a blurry test shot.
- **After the upload, call `label_media`** with `url` (the hosted URL) and a `note`: **one or two plain sentences about
  what the file actually shows**, e.g. "A flat white on a wooden café table, with a laptop and a notebook beside it."
  The note is the caption writer's only way of seeing the picture, so it matters. **Describe only what you can see** —
  no guessed names of people, places, brands or events, no "probably". If you cannot see the file, say so and ask them
  what it shows instead of inventing a note.
- `label_media` also fixes a bad note later: send the same `url` with a new `note`, or an empty `note` to clear it.

## 5. Try it now — `run_autopilot`

Offer it: **`run_autopilot`** runs the same weekly draft immediately, filling only the slots that are still empty, and
works even while the autopilot is off (so they can see what it would do). It is limited to **3 runs a day** and can take
a minute.

Relay what comes back, in their terms:

- `created` — each post: `platform`, `when` (local), `caption`, `id`. Show the captions; they are what will be approved.
- `warnings` — **read them out in full**; they are actionable ("TikTok is not connected: connect it at …", "3 slots had
  nothing left in your media library: upload more JPEG photos or MP4 videos at …", "Could not draft the Instagram post
  for …"). Say what to do about each.
- `emailed` — whether the summary email went out.
- `approvalUrl` — where the drafts are waiting.

If it says `ran: false`, `reason` explains why (not set up, no AI model, no plan, already run) — say that plainly rather
than calling it a failure.

## 6. Say these things plainly

- **Nothing posts without their approval.** The autopilot only ever creates drafts and sends them for approval.
- **An email arrives each week** (when there are drafts or something needs them), with what is waiting and the link.
- **A post approved after its scheduled time goes out at once** — the publisher picks up any approved post whose time
  has passed.
- **Turning it off is theirs**: the switch on `https://social.odux.io/autopilot`, or ask you and you call
  `set_autopilot` with `enabled: false`. Turning it off leaves the drafts already made; they still need to be approved
  or withdrawn.

## 7. Changing it later

Read first (`get_autopilot`), change one thing (`set_autopilot`), read back, and say what changed. A change to the days,
time or zone only affects **future** runs; drafts already created keep their scheduled time.
