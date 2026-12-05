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

A `PreToolUse` hook watches every Bash command. When the command is `social_cli.py approve <id>`, the guard
returns **ask**, so Claude Code shows the user the post's caption and scheduled time and asks them to
confirm. If the guard cannot confirm the post — or fails for any reason — it **denies** (and the hook is
configured to block on failure), because a published post cannot be undone.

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
