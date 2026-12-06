---
description: Report how published posts are doing (insights)
argument-hint: [days]
---
Run `python3 "${CLAUDE_PLUGIN_ROOT:-${SOCIAL_PLUGIN_ROOT}}"/scripts/social_cli.py report --days <days>` (default 7), then read the
Markdown file it writes and give a short summary: which post did best, total reach, and one suggestion. It needs
API mode (`IG_ACCESS_TOKEN` and `ig_user_id`).
