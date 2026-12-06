# ODUX Social Pro

The hosted side of ODUX Social. Drafting happens in Claude; **a human approves each post on the web**, and the server
publishes it — even while your laptop is closed.

**Instagram first, more platforms coming.**

This plug-in has **no hooks and no scripts**. It adds four skills and one remote MCP server, so there is nothing to run
locally and nothing to keep updated.

## What you need

- An ODUX Social account on `https://social.odux.io` (during the beta: the email on the tester list).
- A personal access token from that account.
- Claude Code with MCP support (HTTP servers).

## Set it up

```sh
/plugin install odux-social-pro --marketplace smoolzone/odux-plugins
```

1. Install the plug-in from the ODUX marketplace (`/plugin`).
2. Configure it once (`/plugin configure odux-social-pro@odux`):
   - **ODUX Social token** — mint one while signed in at `https://social.odux.io/tokens` (it is shown once). Stored
     securely by Claude Code and sent as `Authorization: Bearer …`; never put it in a file.
   - **ODUX Social address** — leave `https://social.odux.io/mcp` unless you run your own instance.
3. On `https://social.odux.io`, sign in with Google and press **Connect Instagram** once.

## Install on other clients

The four skills and the `odux-social` MCP server are portable. The Claude Code plug-in wires the token in for you; on
other clients you add the server yourself and paste the token the same way.

1. Mint a personal access token while signed in at `https://social.odux.io/tokens` (it is shown once).
2. Add the MCP server — **Streamable HTTP** at `https://social.odux.io/mcp` — with the header
   `Authorization: Bearer <token>`:
   - **Codex / ChatGPT** — install this repo's portable package (root `plugin.json` + `mcp.json`) and connect the
     `odux-social` server in the app.
   - **Cursor** — **Settings → MCP**, add a Streamable HTTP server with the URL and the `Authorization: Bearer <token>`
     header.
   - **VS Code / GitHub Copilot** — add it in `.vscode/mcp.json`:
     `{"servers":{"odux-social":{"type":"http","url":"https://social.odux.io/mcp","headers":{"Authorization":"Bearer <token>"}}}}`.
3. The four skills (`social-pro-draft`, `social-pro-queue`, `social-pro-approval`, `social-pro-report`) describe the
   same workflow on every client; approval stays a signed-in human's action at `https://social.odux.io/approval`.

## What the skills do

| Skill | What it does |
| --- | --- |
| `social-pro-draft` | Writes a caption in your voice, uploads the media, creates the post (a draft) and asks for approval |
| `social-pro-queue` | Lists what is queued or scheduled, edits a draft, withdraws a post, reads the publishing limit |
| `social-pro-approval` | Hands you the approval link and explains that only a signed-in person can approve |
| `social-pro-report` | Summarises a published post's Instagram insights (reach, likes, comments, saved, shares) |

They call the ODUX Social MCP tools: `list_accounts`, `upload_media`, `create_post`, `list_posts`, `update_post`,
`request_approval`, `cancel_post`, `publishing_limit`, `get_insights`, `get_post`. **There is no tool that approves**:
approval is a human's action on the approval page.

## Free vs Pro — honestly

| | Free [`plugins/social`](https://github.com/smoolzone/odux-plugins/tree/main/plugins/social) | Pro (this plug-in) |
| --- | --- | --- |
| Where it runs | Your machine, in Claude Code | ODUX's server |
| Drafts and a queue | Yes, in a local `queue.json` | Yes, on the service |
| Human approval | You check and publish | A signed-in approval page |
| Publishing | Your own Meta app and token, or hand-off | One shared Meta app; the server publishes |
| Scheduling while the laptop is closed | Only with your own cron/CI | Yes, server-side |
| Media hosting | You host it | Uploaded and hosted for you |
| Insights report | Yes (your token) | Yes (the connected account) |
| Platforms | Instagram | Instagram first, more platforms coming |

Neither version is a bot network: every post is written by you (with Claude) and approved by a person.

## Data and privacy

What this plug-in sends: your token in the `Authorization` header, and the text and media you ask it to post, to the
address in **ODUX Social address** (`https://social.odux.io/mcp` by default — your own instance if you changed it).
Nothing is sent anywhere else.

What the service stores: your posts and their status, uploaded media (served at a public link until 7 days after
publishing), your connected Instagram account's **encrypted** token, your Google account's email and name, and the
hashed personal access token. Instagram tokens are encrypted at rest and are never returned by the API or any tool.

What this plug-in does **not** do: no hooks run, no scripts are executed on your machine, nothing is read from your
files unless you ask it to upload a file you chose. Requests to the service are plain HTTPS.

Removing access: revoke the token at `https://social.odux.io/tokens`, and disconnect Instagram on the same site.

[Privacy](https://github.com/smoolzone/odux-plugins/blob/main/plugins/social-pro/README.md#data-and-privacy).

## Requirements

- Claude Code v2.1.281 or later (remote MCP validation and `${user_config.…}` substitution).
- An ODUX Social account with the Pro plan, or a beta invite.

## License

MIT.
