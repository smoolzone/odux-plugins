# Changelog

All notable changes to the `odux-social` plug-in are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [semantic versioning](https://semver.org/).

## [0.1.0] - 2026-12-05

First release. Drafts Instagram posts in your voice, queues them for a human to approve, then publishes by
hand-off or through Instagram's official Graph API.

### Added

- **Queue and human approval.** `init`, `add`, `list`, `show`, `approve`, `unapprove`; a post data model with only
  the allowed status transitions (`draft → approved → publishing → published | failed`, plus `approved → draft` and
  `failed → draft`); `queue.json` validated on load (unknown fields kept, bad fields named) and written atomically.
- **Approval guard.** A `PreToolUse` hook that asks a human to confirm `approve` and `mark-posted`, denies direct
  `queue.json` edits, and fails closed. Approval records `by: "human"` and a sha256 of the post's content, so any
  later change to the approved fields voids the approval.
- **Handoff mode.** `handoff` copies the caption (`pbcopy` / `Set-Clipboard` / `wl-copy` / `xclip`), opens the media
  folder and Instagram, and prints three steps; `mark-posted` records the post as published. Works on macOS, Linux
  and Windows, no API needed.
- **API mode.** `publish-due` publishes approved, due posts through the Graph API: create a container, poll until
  `FINISHED`, then `media_publish`; carousels create their children first. It resumes a post left in `publishing`
  from its saved `container_id` (never a second container), treats a `PUBLISHED` container as done, reads
  `content_publishing_limit` at run time, never retries `media_publish`, and maps errors (token, permission, rate
  limit, media) to what to do. `--dry-run`, `--poll-timeout` and `--poll-interval` are supported.
- **Reports.** `report --days N` writes `<content_dir>/reports/<date>.md` with reach, likes, comments, saved and
  shares — only the media-insight metrics that exist in the current docs.
- **Skills and commands.** `social-draft`, `social-handoff`, `social-report`, and the `draft`, `queue`, `approve`,
  `handoff` and `report` commands.
- **Workflow template.** `templates/publish-due.yml` for scheduled publishing from a project's own repository
  (documented, not installed).

### Changed

- Renamed the plug-in from `social` to `odux-social` (the folder stays `plugins/social`; commands are now
  `/odux-social:...`).
- Added an `ig_access_token` `userConfig` option (`sensitive: true`); the CLI reads
  `CLAUDE_PLUGIN_OPTION_IG_ACCESS_TOKEN`, then falls back to `IG_ACCESS_TOKEN`.
- The icons (both plug-ins) are 512x512 PNGs, metadata stripped and optimized.
- The access token is sent in the `Authorization: Bearer` header, never in the URL.
- The README has a "Data and privacy" section listing exactly what is sent, where it goes, and what is stored
  locally.

### Fixed

- The Graph API host defaults to `graph.instagram.com` (Business Login for Instagram); `SOCIAL_GRAPH_HOST`
  overrides it to `graph.facebook.com` for Facebook-Login apps.

### Security

- The Instagram access token comes only from `IG_ACCESS_TOKEN`, never touches a file, and is redacted from every
  error message.
