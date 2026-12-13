# Changelog

All notable changes to the `social-pro` plug-in are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [semantic versioning](https://semver.org/).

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
