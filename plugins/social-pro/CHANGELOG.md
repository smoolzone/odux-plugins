# Changelog

All notable changes to the `social-pro` plug-in are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [semantic versioning](https://semver.org/).

## [0.6.0] - 2026-12-13

### Added

- **`social-pro-autopilot`**, a sixth skill, for "post for me every week", "autopilot", "automate my posts": it reads
  `get_autopilot` first and says what is set and what is missing; writes the brand voice with the person from what they
  say and their recent captions, shows it in full and saves it only on agreement (under 4,000 characters); asks for the
  language, platforms, posting days and time, IANA time zone, themes and the draft day/time (default Sunday 10:00) and
  saves them with `set_autopilot`, turning it on only when the person says so; reports the unused media and explains
  that only JPEG photos and MP4 videos are used; uploads with `create_upload_link` and calls `label_media` after each
  upload with one or two plain sentences of what the file shows; offers `run_autopilot` and relays `created`, `warnings`
  and the approval link. It says plainly that nothing posts without approval, that a weekly email arrives, that a post
  approved after its time goes out at once, and that the switch is at `/autopilot`.
- The README lists the sixth skill, the four new tools (`get_autopilot`, `set_autopilot`, `run_autopilot`,
  `label_media`) and explains the autopilot — including that **the captions are written by ODUX Social's AI model, not
  by Claude**.

### Changed

- `social-pro-queue`: `list_posts` and `get_post` return `origin` (`person` or `autopilot`), and the queue marks the
  autopilot's posts.
- `social-pro-draft`: after any upload, call `label_media` so the autopilot's caption writer knows what the file shows.

## [0.5.0] - 2026-12-13

### Added

- **`social-pro-video`**, a fifth skill: one vertical 1080×1920 video for Instagram Reels or TikTok, made with `ffmpeg`
  on the person's computer — a finished clip made vertical (fit and pad, or fill and crop), photos as a slideshow (with
  optional cross-fade), clips normalised and joined, or animated text on a colour or photo. It checks the result with
  `ffprobe` and a still before uploading, and runs commands only with the person's OK.
- Animated text is drawn into a transparent PNG and overlaid with `fade=in:alpha=1`, because the Homebrew `ffmpeg`
  formula has shipped without `drawtext` since January 2026. The PNG is rendered with Pillow (`uv run --no-project
  --with pillow`, or an existing Pillow), or with a Swift/AppKit script (untested here — this Mac's Command Line Tools
  have a compiler/SDK mismatch).
- The skill names the current 8 MB image / 100 MB video caps and says AI-generated video is not supported yet.

### Changed

- `social-pro-draft` uploads a file from the person's computer with **`create_upload_link`** (a one-time, one-hour link
  and a ready `curl`), not base64 `upload_media`; base64 is now only for small images. The cap line reads "images up to
  8 MB, videos up to the `max_video` `create_upload_link` returns (100 MB by default)".
- The README lists the fifth skill, `create_upload_link` among the tools, and says the video skill needs `ffmpeg` and
  asks before running anything.

## [0.4.0] - 2026-12-13

### Added

- **TikTok posts.** `social-pro-draft` asks which platform when the user didn't say — Instagram, TikTok, or both, and
  "both" means two separate posts — and creates a TikTok post as exactly one MP4 video (`platform: "tiktok"`,
  `kind: "reel"`, uploaded with `upload_media`). It never asks for, or sets, who can see the video, comments, Duet,
  Stitch or the brand disclosure: the person chooses those on the approval page, as TikTok requires.
- `social-pro-queue` documents the `platform` field on `list_posts` and `get_post`, and the `tiktok` object on an
  approved TikTok post: `account`, `whoCanSee`, `allowComment`, `allowDuet`, `allowStitch` and `label`.
- `social-pro-approval` explains the TikTok approval page — the account, the privacy choice, interactions, brand
  disclosure and TikTok's declaration — that approving is the person's consent to send the video, and that TikTok may
  take a few minutes to show it.
- The draft skill names the current upload cap: **8 MB per file**.

### Changed

- `social-pro-report` says insights are Instagram only for now; a TikTok post can be listed but not reported on.
- The descriptions in the marketplace and both manifests say "Instagram and TikTok" instead of "Instagram now, TikTok
  next"; "What the skills do" in the README says what each skill does for TikTok.
- The README's privacy section covers the connected TikTok account's encrypted token too.

### Fixed

- The README's install command: `/plugin marketplace add smoolzone/odux-plugins`, then
  `/plugin install odux-social-pro@odux`, the form that worked in a live install on 13 Dec 2026, in place of an
  untested `--marketplace` form. Claude Code asks for the token and the address at install.
- The README says TikTok is in early access while TikTok reviews the ODUX Social app.

## [0.3.0] - 2026-12-13

### Changed

- ODUX Social is now **one plug-in**. The free local `social` plug-in is retired (it stays in git history), and this
  plug-in is the product: `displayName` is "ODUX Social" and the description says what the service adds to Claude.
- The marketplace lists a single social entry; the root README table does too.

### Removed

- The "Free vs Pro — honestly" section of the README, replaced by "Why a plugin, not just Claude": what the service
  does that Claude can't do alone.

### Note

- `"name": "odux-social-pro"` is unchanged on purpose, so an installed plug-in keeps working across the upgrade.

## [0.2.0] - 2026-12-06

### Added

- A portable [Agent Plugins](https://agent-plugins.org) package: a root `plugin.json` and a root `mcp.json`, so the same
  four skills and the `odux-social` MCP server install on any Agent Plugins client (Codex, Cursor, VS Code / GitHub
  Copilot) in addition to Claude Code.
- An "Install on other clients" section in the README: how to add the `odux-social` MCP server and paste your token on
  each client. The token is never stored in the package.

## [0.1.0] - 2026-12-05

### Added

- First release: four skills (`social-pro-draft`, `social-pro-queue`, `social-pro-approval`,
  `social-pro-report`) and the remote `odux-social` MCP server; no hooks and no scripts, so there is nothing to run
  locally.
