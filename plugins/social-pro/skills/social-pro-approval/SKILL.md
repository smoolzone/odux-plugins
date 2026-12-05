---
name: social-pro-approval
description: Explain and hand over the ODUX Social approval link, so a signed-in human approves a post. Use when a post needs approval, or the user asks how approval works.
---

# The approval link

Approval happens **in the browser, by a signed-in human** — never in a tool. The plug-in has no approve tool on purpose.

## Steps

1. If the post is still a draft, call **`request_approval`** with its id. It moves the post to `pending_approval` and
   returns `{ id, status, approvalUrl }`.
2. Give the user the link plainly, for example:

   > Ready for you to approve: <https://social.odux.io/approval/…>
   > A person needs to sign in and press **Approve**. I can't approve it, and the server won't publish it until you do.

3. After they approve, `get_post` shows `approved` and `approvalValid: true`. The server publishes it on its schedule
   (immediately if it had no `scheduled_at`).

## Rules

- Never say a post is approved until `get_post` shows `approved` with `approvalValid: true`.
- If `approvalValid` is `false`, the content changed after approval: ask for it to be sent back and re-approved.
- If the user wants changes after approval, they send it back to draft on the approval page (or you use
  `cancel_post` if it is still `approved`); then edit with `update_post` and request approval again.
- Do not paste the token, and do not open the link with any credentials in it.
