---
name: social-report
description: Summarise how published Instagram posts are doing (reach, likes, comments, saved, shares) into a short Markdown report. Use when the user asks for an Instagram report, how posts performed, or insights.
---

# Reporting on published posts

Run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT:-${SOCIAL_PLUGIN_ROOT}}"/scripts/social_cli.py report --days 7
```

It writes `<content_dir>/reports/<date>.md` with, for each post published in the last N days, its reach, likes,
comments, saved and shares — the media-insight metrics that exist in Instagram's current docs. Posts posted by
hand (no API media id) are listed without metrics. It needs API mode (`IG_ACCESS_TOKEN` and `ig_user_id`).

Then read the file and give the user a short summary: which post did best, the total reach, and one thing to try
next time. Keep it to a few lines; don't paste the whole table unless the user asks.
