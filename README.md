# ODUX plug-ins for Claude Code

Plug-ins that make AI coding agents cheaper to run without losing finished work. They work with an
[ODUX](https://odux.io) gateway.

## Install

```bash
claude plugin marketplace add smoolzone/odux-plugins
claude plugin install odux@odux
```

Or, inside Claude Code: `/plugin marketplace add smoolzone/odux-plugins`, then `/plugin install odux@odux`.

## Plug-ins

| Plug-in | What it does |
|---|---|
| [`odux`](plugins/odux) | Sends whole reads of big files to a cheaper model through your ODUX gateway. The model you pay most for reads only what it edits, and every delegated call is priced and traced. |

## Develop

```bash
python -m pip install pytest
python -m pytest -q tests
claude plugin validate plugins/odux
```

The scripts use only Python's standard library and run on Python 3.9 or later (the `python3` that ships with
macOS).

## License

[MIT](LICENSE)
