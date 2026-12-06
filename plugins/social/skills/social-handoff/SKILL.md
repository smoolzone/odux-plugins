---
name: social-handoff
description: Hand an approved Instagram post to the human to post by hand (handoff mode), then mark it posted. Use when the user wants to post an approved post without the API, or asks how handoff mode works.
---

# Handing a post to the human

Handoff mode works for any Instagram account, with no API and no password. Claude prepares everything and the
human taps Share.

## Steps

1. Check the post is `approved` and its approval is still valid (`list` shows "approval void, content changed"
   when it is not). Then run:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT:-${SOCIAL_PLUGIN_ROOT}}"/scripts/social_cli.py handoff <id>
   ```

   It copies the caption to the clipboard, opens the media folder and `https://www.instagram.com/`, and prints
   three steps for the human.
2. The human creates the post in Instagram, pastes the caption and shares it.
3. When the human says it is live, record it:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT:-${SOCIAL_PLUGIN_ROOT}}"/scripts/social_cli.py mark-posted <id> --url <post url>
   ```

## Rules

- Hand off only `approved` posts whose approval is still valid. If `handoff` says "approval void, content
  changed", tell the human to unapprove and re-approve first.
- Never run `mark-posted` unless the human confirms the post is live.
- No passwords, no browser automation, no unofficial APIs.
