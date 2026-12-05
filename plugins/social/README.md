# ODUX Social

Drafts Instagram posts in your voice and queues them for a human to approve. **A human approves every post.**
No passwords, no browser automation, no unofficial APIs — ever.

## How it works

1. Claude reads your `brand.md` (voice, banned words, hashtags) and drafts posts.
2. Each post sits in a queue with a status, and a human approves it.
3. Publish either by **hand-off** (you tap Share yourself; works for any account) or through
   **Instagram's official API** with your own Meta app (professional accounts only).

## Install

```bash
claude plugin marketplace add smoolzone/odux-plugins
claude plugin install odux-social@odux
```

Then set the plug-in's options with `/plugin configure odux-social@odux`. Start with `social_cli.py init` in a
project to create the content folder.

## The content folder

Each project has a content folder (option `content_dir`, default `social/`):

| Path | What it is |
| --- | --- |
| `brand.md` | Your voice, banned words and hashtags — Claude reads this before drafting |
| `queue.json` | The post queue (`{"version": 1, "posts": [...]}`) |
| `media/` | Local images and videos for hand-off mode |
| `reports/` | Markdown insights reports written by `report` |

## Post statuses

`draft → approved → publishing → published | failed`, plus `approved → draft` and `failed → draft`.
The only moves allowed are: `draft → approved` (human only), `approved → draft`, `approved → publishing`,
`publishing → published`, `publishing → failed`, `failed → draft`. Anything else is an error.

## Commands

Run the CLI from a project folder:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py init
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py add --kind image --caption "..." --media media/photo.jpg
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py list
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py show <id>
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py approve <id>     # asks the user to confirm
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py unapprove <id>
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py handoff <id>     # copies the caption, opens the folder + Instagram
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py mark-posted <id> --url <post url>
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py publish-due        # API mode: publish approved posts that are due
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py report --days 7    # API mode: insights for recent posts
```

Inside Claude Code, `/odux-social:draft`, `/odux-social:queue`, `/odux-social:approve`, `/odux-social:handoff` and
`/odux-social:report` drive these; `publish-due` runs from a terminal or a scheduled job.

## Handoff mode

Handoff mode works for any Instagram account, with no API and no password. `handoff <id>` copies the caption to
the clipboard (`pbcopy` on macOS; `Set-Clipboard` through PowerShell on Windows, which keeps accents and emoji
intact, with `clip` as a fallback; `wl-copy`/`xclip` on Linux; if none is available it prints the caption),
opens the media folder and `https://www.instagram.com/`, and prints three steps. You create the post and tap
Share. When it is live, `mark-posted <id> --url <url>` records it as `published`.

`handoff` marks the post as handed off, and `list` shows "handed off, waiting for mark-posted" until you record
it. A handed-off post is **never** published by the API (`publish-due` skips it), so the same post cannot go out
twice. Only `approved` posts with a still-valid approval can be handed off; `handoff` and `mark-posted` refuse
content that changed since it was approved. Add `--dry-run` to `handoff` to see what it would do without opening
anything.

## API mode

API mode publishes through Instagram's official Graph API, using your own Meta app (professional accounts only).
It needs a public https URL for every media file (Instagram fetches it), and an access token: the `ig_access_token`
setting (stored securely) or `IG_ACCESS_TOKEN` in the environment for scripts and CI. Requests go to
`graph.instagram.com` (this plug-in uses Business Login for Instagram); a Facebook-Login app uses
`graph.facebook.com` — set `SOCIAL_GRAPH_HOST=https://graph.facebook.com` to override. Set `ig_user_id`,
`graph_api_version` and (securely) `ig_access_token` with `/plugin configure odux-social@odux`, then:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py publish-due            # publish due posts
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/social_cli.py publish-due --dry-run  # print the plan, call nothing
```

`publish-due` only starts posts where `is_api_publishable` is true (approved, still-valid approval, not handed
off). The account's `content_publishing_limit` is read at run time and respected, never hard-coded. Each post is
created as a container, polled until `FINISHED`, then published; a post left in `publishing` resumes from its
saved `container_id` and never creates a second one. `media_publish` is never retried, and if a publish's reply
was lost the next run sees the container as `PUBLISHED` and records it without publishing again. Local media (a
path, not an https URL) is refused with a hint to use handoff mode.

Errors say what to do: an expired token → refresh `IG_ACCESS_TOKEN`; a missing permission → add
`instagram_business_content_publish`; a rate limit → wait; rejected media → fix the image or caption, or use
handoff mode.

A ready-to-copy GitHub Actions workflow is in [`templates/publish-due.yml`](templates/publish-due.yml): copy it
into your project's `.github/workflows/`, add the `IG_ACCESS_TOKEN` secret and the `IG_USER_ID` variable. It is
not installed for you.

## Reports

`report --days 7` (API mode) pulls insights for posts published in the last N days and writes
`<content_dir>/reports/<date>.md`. It uses only the media-insight metrics that exist in
[Instagram's docs](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-media/insights)
— reach, likes, comments, saved and shares — for API-published posts; posts posted by hand are listed without
metrics because insights need a media id. `impressions` is deprecated and the `total_*`/`views` metrics are
Facebook-Login-only or in development, so they are not used.

## Data and privacy

The plug-in talks only to Instagram's Graph API, and only when you publish or ask for a report.

**What leaves your machine, and where:** to the Graph API host only — `graph.instagram.com` by default, or the
host set in `SOCIAL_GRAPH_HOST` (for example `https://graph.facebook.com` for a Facebook-Login app) — the plug-in
sends a post's caption and alt text, the **URLs** of its media (Instagram fetches the files itself; local files are
skipped), and your access token, in the `Authorization: Bearer` header. That is all it sends. Drafting, approving,
listing, and hand-off mode make no network requests at all.

The token comes from the `ig_access_token` setting (stored in Claude Code's secure storage) or, for scripts and
CI, from `IG_ACCESS_TOKEN`: the plug-in reads `CLAUDE_PLUGIN_OPTION_IG_ACCESS_TOKEN` first, then falls back to
`IG_ACCESS_TOKEN`. (Claude Code exports saved values to hook processes as `CLAUDE_PLUGIN_OPTION_<KEY>`
([manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference#reference-a-saved-value)); a CLI
run through the shell uses the fallback.) The token is never written to a file, printed, or put in an error
message (text is redacted). Nothing is sent to ODUX or any other server.

**What is stored locally** (in your project, never uploaded): `queue.json` (the queue, each post's status and its
history), `reports/<date>.md` (a report you asked for), `media/`, and `brand.md`. Nothing else is collected.

## Approval guard

The approval guard is a `PreToolUse` hook. It:

- **asks** the user to confirm any Bash command that runs `social_cli.py approve <id>` — the match is broad
  and it still asks when the post can't be read — showing the caption and scheduled time;
- **asks** for any other Bash command that touches `queue.json`;
- **denies** any `Edit`/`Write`/`MultiEdit`/`NotebookEdit` of the queue file: queue changes go through
  `social_cli.py`, never by editing the file.

Approval is also tied to the content: `approve` stores a sha256 of the kind, caption, alt text, media and
scheduled time. If any of those change afterwards the approval is void (`list` and `show` say
"approval void, content changed"), and hand-off and publishing refuse it.

**Requires Claude Code v2.1.295 or later** for the hook's `onFailure: "block"`; on older versions a guard that
crashes lets the command through. The guard prevents mistakes — a slip, a stray edit, an over-eager model —
not a determined process on the same machine that works around it. The real guarantee is the content hash
plus a human approving on the record: even a bypassed hook cannot publish content a person did not approve.

## Roadmap

Hand-off publishing, API publishing (with your own Meta app), and insights are coming in later phases. This
plug-in is the free, open-source foundation; [ODUX Social Cloud](https://odux.io) is the paid hosted version.

## Develop

```bash
python -m pip install pytest
python -m pytest -q tests
claude plugin validate plugins/social
```

The scripts use only Python's standard library and run on Python 3.9 or later.

Before releasing, run the [live test checklist](https://github.com/smoolzone/odux-plugins/blob/main/docs/social-live-test.md)
once against a test Meta app and a throwaway Instagram professional account. Changes are listed in the
[changelog](CHANGELOG.md).

## License

[MIT](LICENSE)
