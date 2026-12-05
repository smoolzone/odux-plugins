# ODUX Social plug-in — live test checklist

A one-time, **human-run** test of the `odux-social` plug-in against a **test** Meta app and a **throwaway** Instagram
professional account, before tagging a release. Do not run this against a real customer account, a production
Meta app, or the ODUX servers. If any step looks like it would act on your real account, stop.

Insights and publishing both need API mode, so this checklist exercises both. Keep the access token only in your
shell environment — never commit it or paste it into a chat.

## Prerequisites

- A **test** Meta app (App Dashboard) with the Instagram product and **Business Login for Instagram** set up, a
  redirect URI, and these scopes: `instagram_business_basic`, `instagram_business_content_publish`,
  `instagram_business_manage_insights`.
- A **throwaway** Instagram professional (business or creator) account the test app may access.
- Three **public `https://`** image URLs (one for the single image, two for the carousel). Instagram fetches media
  itself, so a local path will not work in API mode.
- Claude Code with the `odux-social` plug-in installed, and Python 3.9+.

The `handoff` path needs no account or token and is covered by the unit tests; this checklist is about the API.

## 1. Prepare the project

```bash
mkdir ~/social-live-test && cd ~/social-live-test
export PLUGIN=<the odux-social plug-in folder; Claude Code's /plugin → odux-social shows it>
export CLAUDE_PLUGIN_OPTION_CONTENT_DIR=social
python3 "$PLUGIN/scripts/social_cli.py" init
```

- [ ] `social/brand.md`, `social/media/` and `social/queue.json` were created.
- [ ] Put a couple of lines in `social/brand.md` (voice, hashtags) so a draft reads in your voice.
- [ ] Set the account id: `export CLAUDE_PLUGIN_OPTION_IG_USER_ID=<throwaway account id>` (or set it in
      `/plugin configure odux-social@odux`). Leave the API version at its default.

## 2. Connect (a long-lived token)

Do a Business Login for Instagram to get an authorization `code`, then exchange it for a short-lived token and
that for a long-lived (60-day) token, server-side with your app secret:
<https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/business-login>.

```bash
export IG_ACCESS_TOKEN=<long-lived token>
```

- [ ] Or set it once in `/plugin configure odux-social@odux` under **Instagram access token** (`ig_access_token`,
      stored securely). The plug-in reads `CLAUDE_PLUGIN_OPTION_IG_ACCESS_TOKEN` first, then falls back to
      `IG_ACCESS_TOKEN`; a CLI run through the shell uses the fallback.
- [ ] Requests go to `graph.instagram.com` (Business Login for Instagram). If your test app uses Facebook Login,
      also `export SOCIAL_GRAPH_HOST=https://graph.facebook.com`.
- [ ] `echo "${IG_ACCESS_TOKEN:0:4}…"` shows only a prefix — the token lives in your shell, not a file.

## 3. Approve an image post (the guard must ask)

```bash
python3 "$PLUGIN/scripts/social_cli.py" add --kind image --caption "Live test image" \
  --alt-text "A test image" --media https://<public>/image.jpg
```

- [ ] `list` shows the post as `draft`.
- [ ] Approve it (in Claude Code, ask it to approve; or run `approve <id>` yourself). **Expected:** the approval
      guard prompts you to confirm the caption and scheduled time. Approve.
- [ ] `list` now shows `approved`.

## 4. Dry run (calls nothing)

```bash
python3 "$PLUGIN/scripts/social_cli.py" publish-due --dry-run
```

- [ ] Prints `would publish post <id> (image)` and `would read the publishing limit before publishing`.
- [ ] Nothing is published; `list` still shows `approved`.

## 5. Publish the image

```bash
python3 "$PLUGIN/scripts/social_cli.py" publish-due
```

- [ ] Prints `published 1: <id>`.
- [ ] `show <id>` shows `status: published` and a numeric `remote_id` (the media id).
- [ ] The image is **live** on the throwaway account.

## 6. Publish a carousel

```bash
python3 "$PLUGIN/scripts/social_cli.py" add --kind carousel --caption "Live test carousel" \
  --media https://<public>/a.jpg https://<public>/b.jpg
```

- [ ] Approve it (the guard asks again), then run `publish-due`.
- [ ] A carousel of two images appears on the account; `show` shows `published` with a media id.

## 7. Resume after Ctrl-C (no duplicate)

```bash
python3 "$PLUGIN/scripts/social_cli.py" add --kind image --caption "Resume test" --media https://<public>/c.jpg
# approve it, then start publishing with a slow poll and press Ctrl-C during the wait:
python3 "$PLUGIN/scripts/social_cli.py" publish-due --poll-interval 20
```

- [ ] After Ctrl-C, `show <id>` shows `status: publishing` with a `container_id` set.
- [ ] Re-run `python3 "$PLUGIN/scripts/social_cli.py" publish-due`.
- [ ] It prints `published 1` and resumes the **same** container.
- [ ] **Exactly one** new post appears on the account — not two.

## 8. Report

```bash
python3 "$PLUGIN/scripts/social_cli.py" report --days 7
```

- [ ] Writes `social/reports/<date>.md`.
- [ ] Each API-published post has a table: reach, likes, comments, saved, shares (only those metrics).
- [ ] Hand-posted posts (if any) are listed as `posted by hand (no API insights)`.
- [ ] Insights can lag up to ~48 hours, so small or zero numbers right after publishing are normal.

## 9. Clean up

- [ ] Delete the test posts from the throwaway account.
- [ ] `unset IG_ACCESS_TOKEN`; rotate or discard the test token.
- [ ] Remove the throwaway project and, if unused, the test Meta app.

## Results

| Step | Expected | Pass? | Notes |
| --- | --- | --- | --- |
| 1. init | content folder created | | |
| 2. connect | token in env only | | |
| 3. approve | guard asks, then approved | | |
| 4. dry-run | plan printed, nothing published | | |
| 5. image | published, media id, live | | |
| 6. carousel | 2-image carousel live | | |
| 7. resume | one post, not two | | |
| 8. report | `reports/<date>.md` with metrics | | |

## If something goes wrong

The error messages say what to do, but for reference:

- **token is missing, expired or invalid** — refresh the long-lived token and update `IG_ACCESS_TOKEN`.
- **the app lacks permission** — add `instagram_business_content_publish` (and `instagram_business_manage_insights`
  for the report) and re-authorize.
- **rate-limiting / daily limit** — wait and run `publish-due` again (the limit resets in a 24-hour window).
- **Instagram rejected the media** — the image must be a public `https` JPEG, aspect ratio 4:5 to 1.91:1, under
  8 MiB, caption under 2,200 characters. Carousels need 2 to 10 items.
- **report says "posted by hand"** — that post has no API media id (it was posted by hand), so it has no insights.
- **a post is stuck in "publishing"** — run `publish-due` again; it reads the container status and either records
  it or publishes, never creating a second container.

