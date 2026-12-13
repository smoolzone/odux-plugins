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

## A TikTok post

TikTok requires the person to make a few choices that only they can make. For a TikTok post the approval page shows:

- **the account** the video is posted as (its nickname and @username), with a preview of the video;
- **who can see the video** — a privacy choice from that account's own options, with no default;
- **interactions** — Comment, Duet and Stitch, off unless the person turns them on, and greyed out where the TikTok
  account has them off;
- **brand disclosure** — whether the video promotes the person's own brand ("Promotional content") or a third party
  ("Branded content", which cannot be private);
- **TikTok's declaration** — the Music Usage Confirmation, plus the Branded Content Policy for branded content.

Approving is the person's consent to send that video to TikTok. Do not answer those questions for them, and do not try
to set them through a tool — they belong to the human, and the server records them with the approval.

Once it is sent, TikTok processes the video, so it may take a few minutes to appear on the profile. Say that, and do
not call the post late or failed while it is still processing.

## Rules

- Never say a post is approved until `get_post` shows `approved` with `approvalValid: true`.
- If `approvalValid` is `false`, the content changed after approval: ask for it to be sent back and re-approved.
- If the user wants changes after approval, they send it back to draft on the approval page (or you use
  `cancel_post` if it is still `approved`); then edit with `update_post` and request approval again.
- Do not paste the token, and do not open the link with any credentials in it.
