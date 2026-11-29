---
name: publish-to-vk
description: >
  Publish a finished post to VK from a JSON file in ./posts/.
  Use when the user says "publish to VK", "post to VK",
  or explicitly asks to publish a specific file from posts/.
disable-model-invocation: true
allowed-tools:
  - Read
  - Bash
license: Complete terms in LICENSE.txt
---

# publish-to-vk

Publish a finished post from `./posts/*.json` to a VK community via the
VK API. This skill is the fourth stage of the EQ content pipeline; it
consumes already-generated and already-humanized content and never
modifies it.

## Purpose

Read a JSON file from `./posts/`, extract `platforms.vk.content` and
`platforms.vk.image_filename` (if present), and publish them to the
target VK community using `wall.post` (with image upload when needed).

## Trigger Conditions

Activate only when the user explicitly asks to publish to VK **and**
the target JSON file is named or unambiguously identifiable from
context (e.g. "the last post we made").

**Never activate automatically.** This operation has external side
effects and requires explicit user intent. If the file is not
identifiable, ask: "Which JSON file from `posts/` should I publish?"

## Prerequisites

- The JSON must exist under `./posts/` and contain a `platforms.vk`
  object with a non-empty `content` field.
- `VK_ACCESS_TOKEN` and `VK_GROUP_ID` must be present in the
  project-root `.env` file (see **Credentials**).

## Credentials

- `VK_ACCESS_TOKEN` and `VK_GROUP_ID` are read **exclusively** from the
  project-root `.env` file via `python-dotenv`.
- Never hard-code them, never pass them as CLI arguments, never fall
  back to shell environment variables, never echo them.
- `.env` is read-only for this skill: never create, modify, or write to
  it. If absent, instruct the user to copy `.env.example` and fill it in.
- The token must carry `wall` and `photos` scopes and belong to the
  **community** (управление → работа с API → ключ доступа сообщества).
- Startup verification: if either variable is missing or empty, abort
  **before any network call** and return
  `ok: false, error_msg: "Missing <VAR>"`.

## Logging

- The script writes a rotating log to `logs/publish-to-vk.log`
  (DEBUG level; 1 MB × 3 backups). This is the first place to look on
  failure.
- Console (stderr) receives only WARNING/ERROR. The normal output
  channel is the structured JSON result on stdout.
- The token is **never** written to the log — only a redacted
  fingerprint (last 4 characters) at startup.
- Each VK API call is bracketed by INFO lines; exceptions use
  `logger.exception` for a full traceback.
- The log level can be overridden with `PUBLISH_TO_VK_LOG_LEVEL`
  (default `DEBUG` to file, `WARNING` to console).
- On any failure, `log_path` is returned so the user can inspect the
  full trace.

## Workflow

0. Load `.env` from the project root; verify `VK_ACCESS_TOKEN` and
   `VK_GROUP_ID` are present and non-empty. On missing values, stop and
   report which one (no network call is attempted).
1. Read `./posts/<filename>.json`; extract `platforms.vk.content`,
   `platforms.vk.image_filename` (if present), and `source.title`.
   Verify `content` is not empty; abort if it is.
2. If `image_filename` is present, run the image-upload flow in order:
   `photos.getWallUploadServer` → upload the file (multipart) →
   `photos.saveWallPhoto`. Collect the resulting `attachment` string
   (`photo<owner_id>_<id>`). Skip this step entirely if no image.
3. Call `wall.post` with:
   - `message = platforms.vk.content`
   - `attachments = <attachment>` (omit if no image)
   - `owner_id = -int(VK_GROUP_ID)`
   - `from_group = 1`
4. Capture `post_id` from the response and return it.
5. On any VK API error, capture `error_code` and `error_msg`, scrub the
   token from the message, and return `ok: false` with `log_path`.

## Output Format

Always return a single JSON object on stdout:

```json
{
  "ok": true,
  "post_id": 12345,
  "log_path": "/abs/path/logs/publish-to-vk.log"
}
```

On failure:

```json
{
  "ok": false,
  "error_code": 27,
  "error_msg": "Group authorization failed: invalid token type",
  "log_path": "/abs/path/logs/publish-to-vk.log"
}
```

Fields:
- `ok` (bool, required)
- `post_id` (int, on success)
- `error_code` / `error_msg` (on failure — e.g. 15 "no rights",
  27 "invalid token type", 100 "invalid parameters")
- `log_path` (string, always returned)

## Do This / Not This

### Do This
User: "Publish `posts/eq-2026-05-12.json` to VK"
→ Load `.env`, verify variables, read the JSON, verify `content`,
upload image if present, call `wall.post`, return `post_id` and
`log_path`.

### Not This
User: "Publish to VK"
→ Do not guess the file. Ask: "Which JSON file from `posts/` should I
publish?"

### Not This
Do not print `VK_ACCESS_TOKEN` — not fully, not partially, not in logs,
not in error messages.

### Not This
Do not modify the JSON after publishing. Do not write `post_id` back
into the file (the schema does not include it).

### Not This
Do not retry on failure automatically. A single retry is allowed only
for network timeouts; VK API errors (4xx) must be surfaced to the user.

## Constraints

- **Never** generate, modify, or "improve" the content — only publish.
- **Never** print, log, or return the token or any substring longer than
  the last 4 characters.
- Never create or modify `.env`; never fall back to shell env.
- Never write to any path outside `./logs/` (the script's own log file).
- On timeouts only, allow at most one retry; on VK API errors, return
  immediately.

## Notes

- If the user wants to change the published text, return to the
  `/eq-to-social` or `/rumanizer` stage — do not edit and republish in
  one step.
- The published content is expected to be Russian and to include a link
  to the source (per project style rules); this skill does not verify
  those — it trusts the output of the earlier stages.
- VK error code 27 ("invalid token type") means the token is a user account
  token; replace it with the community token (управление → работа с API).
- VK image upload is a three-step flow: `photos.getWallUploadServer` →
  multipart upload → `photos.saveWallPhoto`. Only the final `attachment`
  string is passed to `wall.post`.

## Invocation

Run from the project root:

```bash
python3 .claude/skills/publish-to-vk/publish.py posts/<filename>.json
```
