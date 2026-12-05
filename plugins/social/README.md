# Social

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
claude plugin install social@odux
```

Then set the plug-in's options with `/plugin configure social@odux`. Start with `social_cli.py init` in a
project to create the content folder.

## The content folder

Each project has a content folder (option `content_dir`, default `social/`):

| Path | What it is |
| --- | --- |
| `brand.md` | Your voice, banned words and hashtags — Claude reads this before drafting |
| `queue.json` | The post queue (`{"version": 1, "posts": [...]}`) |
| `media/` | Local images and videos for hand-off mode |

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
```

Inside Claude Code, the `/social:draft`, `/social:queue` and `/social:approve` commands drive these.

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

## License

[MIT](LICENSE)
