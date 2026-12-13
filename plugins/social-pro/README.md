# ODUX Social

Drafting happens in Claude; **a human approves each post on the web**, and the service publishes it — even while your
laptop is closed.

**Instagram and TikTok.**

This plug-in has **no hooks and no scripts**. It adds six skills and one remote MCP server, so there is nothing to keep
updated. The one thing that runs on your computer is `ffmpeg`, and only if you ask the video skill to make a video.

## What you need

- An ODUX Social account on `https://social.odux.io` (during the beta: the email on the tester list).
- A personal access token from that account.
- Claude Code with MCP support (HTTP servers).

## Set it up

In Claude Code:

```sh
/plugin marketplace add smoolzone/odux-plugins
/plugin install odux-social-pro@odux
```

1. Install the plug-in from the ODUX marketplace, as above.
2. Claude Code asks for two settings when you install it:
   - **ODUX Social token** — mint one while signed in at `https://social.odux.io/tokens` (it is shown once). Stored
     securely by Claude Code and sent as `Authorization: Bearer …`; never put it in a file.
   - **ODUX Social address** — leave `https://social.odux.io/mcp` unless you run your own instance.
3. On `https://social.odux.io`, sign in with Google and press **Connect Instagram** once — and **Connect TikTok** too
   if you want to post videos there.

**TikTok is in early access.** Until TikTok finishes reviewing the ODUX Social app, connecting a TikTok account and
posting to it may be limited — for example, videos may only be posted as private ("Only me").

## Install on other clients

The six skills and the `odux-social` MCP server are portable. The Claude Code plug-in wires the token in for you; on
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
3. The six skills (`social-pro-draft`, `social-pro-video`, `social-pro-autopilot`, `social-pro-queue`,
   `social-pro-approval`, `social-pro-report`) describe the same workflow on every client; approval stays a signed-in
   human's action at `https://social.odux.io/approval`.

## What the skills do

| Skill | What it does |
| --- | --- |
| `social-pro-draft` | Writes a caption in your voice, uploads the media and creates the draft — an Instagram post, or a TikTok video (one MP4) — then asks for approval |
| `social-pro-video` | Makes one vertical 1080×1920 video on your computer with `ffmpeg`: a finished clip made vertical, photos as a slideshow, clips joined, or animated text on a colour or photo. Checks it, uploads it with a one-time link, then hands it to `social-pro-draft` |
| `social-pro-autopilot` | Sets up the weekly autopilot with you: the brand voice, language, platforms, posting days and time, zone, themes and when it drafts; then labels your media so the drafts know what is in each photo. Can trigger a run now and reads back what it created and what needs you |
| `social-pro-queue` | Lists what is queued or scheduled with its platform, shows a TikTok post's approved settings (account, who can see it, comments/Duet/Stitch, label), edits a draft, withdraws a post, reads the publishing limit |
| `social-pro-approval` | Hands you the approval link and explains that only a signed-in person can approve; for TikTok, that page is also where they choose the privacy, interactions and brand disclosure |
| `social-pro-report` | Summarises a published post's Instagram insights (reach, likes, comments, saved, shares) — Instagram only for now |

They call the ODUX Social MCP tools: `list_accounts`, `list_media`, `upload_media`, `create_upload_link`, `label_media`,
`create_post`, `list_posts`, `update_post`, `request_approval`, `cancel_post`, `publishing_limit`, `get_insights`,
`get_post`, `get_autopilot`, `set_autopilot`, `run_autopilot`. **There is no tool that approves**: approval is a human's
action on the approval page.

**The autopilot** drafts the coming week's posts once a week — from your brand voice, your themes and the unused photos
and videos in your media library — schedules them, sends them for approval and emails you. **The captions are written by
ODUX Social's own AI model, not by Claude**: Claude sets the autopilot up with you, writes the brand voice with you and
labels your media (the model cannot see the files, so your notes are how it knows what each photo shows). Turn it on or
off at `https://social.odux.io/autopilot`, and nothing is posted without your approval.

`create_upload_link` is how a file on your computer — above all a video — gets to ODUX Social: it returns a one-time,
one-hour link and a ready `curl` command (or a page you open and pick the file on), and the bytes go straight from your
machine to the service, never through the conversation.

**The video skill needs `ffmpeg` on your computer** (`brew install ffmpeg` on macOS) and it **runs commands only with
your OK** — it says what it is about to run before it runs it. Nothing is installed without asking you.

## Why a plugin, not just Claude

Claude writes the posts. The service does what Claude can't do on its own:

- **Connect your accounts through the official apps** — Instagram and TikTok — with no developer app of your own to
  register.
- **Host the media at public links** — Instagram and TikTok fetch the file themselves, so a path on your laptop won't
  do.
- **Publish on schedule while your laptop is closed** — the server runs the queue, not your machine.
- **Respect each platform's limits** — Instagram's publishing limit is read before every publish, and a TikTok video
  longer than the account allows cannot be approved.
- **Read insights** — reach, likes, comments, saved and shares for each published Instagram post (TikTok insights are
  not read yet).

Every post is approved by a person: Claude drafts it, a signed-in human approves it on the page, and only then does the
service publish.

## Data and privacy

What this plug-in sends: your token in the `Authorization` header, and the text and media you ask it to post, to the
address in **ODUX Social address** (`https://social.odux.io/mcp` by default — your own instance if you changed it).
Nothing is sent anywhere else.

What the service stores: your posts and their status, uploaded media (served at a public link until 7 days after
publishing), your connected Instagram and TikTok accounts' **encrypted** tokens, your Google account's email and name,
and the hashed personal access token. Those tokens are encrypted at rest and are never returned by the API or any
tool.

What this plug-in does **not** do: no hooks run, no scripts are executed on your machine, nothing is read from your
files unless you ask it to upload a file you chose. Requests to the service are plain HTTPS.

Removing access: revoke the token at `https://social.odux.io/tokens`, and disconnect Instagram or TikTok on the same
site.

[Privacy](https://github.com/smoolzone/odux-plugins/blob/main/plugins/social-pro/README.md#data-and-privacy).

## Requirements

- Claude Code v2.1.281 or later (remote MCP validation and `${user_config.…}` substitution).
- An active ODUX Social account (see [What you need](#what-you-need)).

## License

MIT.
