# ODUX plug-ins for Claude Code

Plug-ins that make AI coding agents cheaper to run without losing finished work. They work with an
[ODUX](https://odux.io) gateway.

## Install

```bash
claude plugin marketplace add smoolzone/odux-plugins
claude plugin install odux@odux
```

Or, inside Claude Code: `/plugin marketplace add smoolzone/odux-plugins`, then `/plugin install odux@odux`.

Then set the plug-in's options (the reading model, your gateway's address) with `/plugin configure odux@odux` in
Claude Code, and put your ODUX key in `IA_API_KEY`. See the plug-in's [README](plugins/odux/README.md).

## Plug-ins

| Plug-in | What it does |
|---|---|
| [`odux`](plugins/odux) | Sends whole reads of big files to a cheaper model through your ODUX gateway. The model you pay most for reads only what it edits, and every delegated call is priced and traced. |
| [`ODUX Social`](plugins/social-pro) | Claude writes your posts; the service connects your accounts, hosts the media, and publishes on schedule after you approve, even while your laptop is closed. Instagram and TikTok. |

`ODUX Social` can also make a vertical video from your own clips or photos. That part runs `ffmpeg` on your computer,
and it runs commands only with your OK — see the [plug-in's README](plugins/social-pro/README.md).

It can run an autopilot too: each week it drafts your posts — `get_autopilot`, `set_autopilot`, `run_autopilot` and
`label_media` — from your media library and brand voice, emails them to you, and waits for your approval. The captions
are written by ODUX Social's own AI model, not by Claude.

## Develop

```bash
python -m pip install pytest
python -m pytest -q tests
claude plugin validate plugins/odux
claude plugin validate plugins/social-pro
```

The scripts use only Python's standard library and run on Python 3.9 or later.

## License

[MIT](LICENSE)
