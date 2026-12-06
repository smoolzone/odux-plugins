---
description: Hand an approved post to the human to post by hand
argument-hint: [post-id]
---
Ask which approved post to hand off, then run
`python3 "${CLAUDE_PLUGIN_ROOT:-${SOCIAL_PLUGIN_ROOT}}"/scripts/social_cli.py handoff <id>` and tell the human the three steps it
prints. When the human confirms the post is live, run
`python3 "${CLAUDE_PLUGIN_ROOT:-${SOCIAL_PLUGIN_ROOT}}"/scripts/social_cli.py mark-posted <id> --url <post url>`. Only approved posts
with a valid approval can be handed off; never mark a post posted unless the human says it is live.
