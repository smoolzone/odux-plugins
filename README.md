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
| [`social`](plugins/social) | Drafts Instagram posts in your voice and queues them for a human to approve, then publishes by hand-off or through Instagram's official API. |
| [`social-pro`](plugins/social-pro) | The hosted ODUX Social: drafts, media upload and a human approval page on social.odux.io, published from the server while your laptop is closed. |

## Develop

```bash
python -m pip install pytest
python -m pytest -q tests
claude plugin validate plugins/odux plugins/social plugins/social-pro
```

The scripts use only Python's standard library and run on Python 3.9 or later.

## License

[MIT](LICENSE)
