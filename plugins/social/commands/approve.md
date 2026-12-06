---
description: Approve a queued post (asks the human to confirm)
argument-hint: [post-id]
---
Ask the user which post to approve, then run
`python3 "${CLAUDE_PLUGIN_ROOT:-${SOCIAL_PLUGIN_ROOT}}"/scripts/social_cli.py approve <id>`. The approval guard will ask the user to
confirm the caption and scheduled time — never bypass it, and never approve a post yourself.
