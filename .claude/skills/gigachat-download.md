---
name: gigachat-download
description: Downloads a GigaChat-generated image to posts/ directory. Auto-activates immediately after mcp__gigachat__generate_image returns a result containing <img src="UUID">.
trigger: Automatically activate immediately after mcp__gigachat__generate_image tool returns a result containing <img src="...">, without waiting for the user to ask.
---

## Purpose

After `mcp__gigachat__generate_image` returns a response containing `<img src="UUID" fuse="true"/>`, immediately download the image to `./posts/`.

## Steps

1. Extract UUID from the pattern `<img src="UUID"` in the tool result.
2. Set output filename: `gigachat_<first-8-chars-of-UUID>.jpg`
3. Run the command below, substituting `{UUID}` and `{FILENAME}`:

```bash
mkdir -p /home/bafan/projects/eq-congen/posts && \
AUTH_KEY=$(python3 -I -c "
import json
with open('/home/bafan/.claude.json') as f:
    d=json.load(f)
print(d['projects']['/home/bafan/projects/eq-congen']['mcpServers']['gigachat']['env']['GIGACHAT_AUTH_KEY'])
") && \
TOKEN=$(curl -s --insecure \
  -X POST 'https://ngw.devices.sberbank.ru:9443/api/v2/oauth' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -H 'Accept: application/json' \
  -H "Authorization: Bearer $AUTH_KEY" \
  --data-urlencode 'scope=GIGACHAT_API_PERS' \
  | python3 -I -c "import sys,json; print(json.load(sys.stdin)['access_token'])") && \
curl -s --insecure \
  -H "Authorization: Bearer $TOKEN" \
  "https://gigachat.devices.sberbank.ru/api/v1/files/{UUID}/content" \
  -o "/home/bafan/projects/eq-congen/posts/{FILENAME}.jpg" && \
file "/home/bafan/projects/eq-congen/posts/{FILENAME}.jpg"
```

4. Report the saved path to the user.

## Error handling

- If `AUTH_KEY` extraction fails: stop and report the error.
- If TOKEN request returns non-JSON: stop and report.
- If the downloaded file is not a JPEG: report the actual file type.
