---
name: gigachat-download
version: 1.0.0
description: Downloads a GigaChat-generated image to posts/ directory and records the filename in the social-content JSON. Auto-activates immediately after mcp__gigachat__generate_image returns a result containing <img src="UUID">.
trigger: Automatically activate immediately after mcp__gigachat__generate_image tool returns a result containing <img src="...">, without waiting for the user to ask.
allowed-tools: Bash(python3 *), Bash(mkdir *), Bash(curl *), Bash(file *), Bash(source *), Read, Edit
license: Complete terms in LICENSE.txt
---

## Purpose

After `mcp__gigachat__generate_image` returns a response containing `<img src="UUID" fuse="true"/>`, immediately:
1. Download the image to `./posts/`.
2. Record the resulting filename in the corresponding platform object of the social-content JSON.

## Prerequisites

The project root must contain a `.env` file with the following variable:

```
GIGACHAT_AUTH_KEY=<your-auth-key>
```

The `.env` file must be listed in `.gitignore` — never commit the key.

## Steps

1. Extract UUID from the pattern `<img src="UUID"` in the tool result.
2. Set output filename: `gigachat_<first-8-chars-of-UUID>.jpg`
3. Run the command below from the project root, substituting `{UUID}` and `{FILENAME}`:

```bash
mkdir -p posts && \
set -a && source .env && set +a && \
TOKEN=$(curl -s --insecure \
  -X POST 'https://ngw.devices.sberbank.ru:9443/api/v2/oauth' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -H 'Accept: application/json' \
  -H "Authorization: Basic $GIGACHAT_AUTH_KEY" \
  -H "RqUID: $(cat /proc/sys/kernel/random/uuid)" \
  --data-urlencode 'scope=GIGACHAT_API_PERS' \
  | python3 -I -c "import sys,json; print(json.load(sys.stdin)['access_token'])") && \
curl -s --insecure \
  -H "Authorization: Bearer $TOKEN" \
  "https://gigachat.devices.sberbank.ru/api/v1/files/{UUID}/content" \
  -o "posts/{FILENAME}.jpg" && \
file "posts/{FILENAME}.jpg"
```

4. Update the social-content JSON with the downloaded filename:
   - **JSON path**: prefer the path passed from the calling context (`eq-to-social` should pass it explicitly).
     Fall back to the most recent `posts/*-social-content.json` only if no path was provided.
   - **Platform**: extract from the calling context — one of `telegram`, `dzen`, `vk`.
   - Write the filename into `.platforms[{PLATFORM}].image_filename` using Python (no `jq` dependency):

```bash
JSON_FILE="{JSON_FILE}"      # path from context; fallback: JSON_FILE=$(ls -t posts/*-social-content.json | head -1)
PLATFORM="{PLATFORM}"        # telegram | dzen | vk
python3 -I -c "
import json, sys
fname, platform, path = sys.argv[1], sys.argv[2], sys.argv[3]
with open(path) as f:
    d = json.load(f)
d.setdefault('platforms', {}).setdefault(platform, {})['image_filename'] = fname
with open(path, 'w') as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
print(f'Updated {path}: platforms.{platform}.image_filename = {fname}')
" "{FILENAME}.jpg" "$PLATFORM" "$JSON_FILE"
```

5. Report to the user: the saved image path and the updated JSON field (`platforms.<platform>.image_filename`).

## Error handling

- If `.env` is missing or `GIGACHAT_AUTH_KEY` is not set: stop and report the error.
- If TOKEN request returns non-JSON: stop and report.
- If the downloaded file is not a JPEG: report the actual file type.
- If the JSON path cannot be determined: append the mapping to `posts/downloads.log` in the format `<uuid> <filename>` and report this to the user.
- If the platform cannot be determined: append to `posts/downloads.log` instead of updating JSON, and report this to the user.
