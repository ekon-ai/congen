# EQ Content Pipeline — Claude Code Agent

A Claude Code agentic pipeline that transforms Emotional Intelligence (EQ) articles into ready-to-publish posts for **Telegram**, **Dzen**, and **VKontakte**, complete with AI-generated images via GigaChat.

> **Language / Язык:** This README is in English. A Russian version is maintained in [README.ru.md](README.ru.md) for the Russian-speaking community — contributions to keep both in sync are welcome.

---

## What it does

1. **Reads** a source article (URL, local file, or pasted text).
2. **Generates** platform-specific posts (Telegram · Dzen · VK) with correct length, tone, and hashtags.
3. **Humanizes** the AI draft — removes clichés, bureaucratic language, and AI patterns.
4. **Creates images** for each platform via GigaChat (Sberbank's generative AI) in the right aspect ratio.
5. **Validates** the resulting JSON before publishing.
6. **Publishes** to your VK community with one command.

![Published VK post](screenshot/final-result.png)

---

## Prerequisites

| Requirement | Notes |
|---|---|
| [Claude Code](https://claude.ai/code) | CLI or desktop app |
| Node.js ≥ 18 | For the GigaChat MCP server |
| Python 3.8+ | For the publish script and image download |
| `python-dotenv` | `pip install python-dotenv` |
| GigaChat API key | [Sberbank GigaChat](https://developers.sber.ru/portal/products/gigachat) personal account |
| VK community token | With `wall` + `photos` scopes |

---

## Setup

### 1. Clone and configure credentials

```bash
git clone <your-fork-url>
cd eq-congen
cp .env.example .env
```

Fill in `.env`:

```dotenv
# GigaChat API — Base64-encoded "ClientID:ClientSecret" from Sberbank console
GIGACHAT_AUTH_KEY=your_base64_encoded_key_here

# Log level for publish-to-vk (optional, default: INFO)
LOG_LEVEL=INFO

# VK — community token (not user token!) with wall + photos scopes
VK_ACCESS_TOKEN=your_vk_community_token_here
VK_GROUP_ID=your_group_id_here
```

> ⚠️ `.env` is in `.gitignore` — never commit it. Only `.env.example` (with empty values) lives in the repository.

### 2. Add the GigaChat MCP server to Claude Code

The pipeline uses an MCP server for GigaChat image generation. Register it for this project:

```bash
claude mcp add gigachat \
  --transport stdio \
  -- npx -y @theyahia/gigachat-mcp
```

Pass the credentials and CA bundle as environment variables using `--env` flags:

```bash
claude mcp add gigachat \
  --transport stdio \
  --env GIGACHAT_AUTH_KEY=<your_base64_key> \
  --env NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt \
  -- npx -y @theyahia/gigachat-mcp
```

This writes the MCP entry into `~/.claude.json` under your project. The resulting config looks like:

```json
{
  "projects": {
    "/path/to/eq-congen": {
      "mcpServers": {
        "gigachat": {
          "type": "stdio",
          "command": "npx",
          "args": ["-y", "@theyahia/gigachat-mcp"],
          "env": {
            "GIGACHAT_AUTH_KEY": "<your_base64_key>",
            "NODE_EXTRA_CA_CERTS": "/etc/ssl/certs/ca-certificates.crt"
          }
        }
      }
    }
  }
}
```

`NODE_EXTRA_CA_CERTS` tells the Node.js MCP process to trust the system CA bundle, which must include the Russian trusted root certificates (see TLS note below).

> **TLS note:** GigaChat endpoints (`ngw.devices.sberbank.ru`, `gigachat.devices.sberbank.ru`) use a certificate chain rooted in the Russian National CA. Install the Russian trusted root certificates into your system trust store following the official guide at **[gosuslugi.ru/landing/crt](https://www.gosuslugi.ru/landing/crt)**. The pipeline falls back to `--insecure` for `curl` calls, but the MCP server (Node.js) needs `NODE_EXTRA_CA_CERTS` to point at the updated CA bundle for TLS to succeed without that flag.

### 3. Install Python dependencies

```bash
pip install python-dotenv requests
```

### 4. Verify the directory structure

```
eq-congen/
├── .env               ← your secrets (never commit)
├── .env.example       ← template committed to the repo
├── CLAUDE.md          ← pipeline rules for Claude
├── posts/             ← generated JSON + downloaded images (output)
├── logs/              ← runtime logs (auto-created)
└── .claude/
    ├── skills/
    │   ├── eq-to-social/   ← content generation skill
    │   ├── rumanizer/      ← text humanization skill
    │   └── publish-to-vk/  ← VK publishing skill + publish.py
    └── agents/
        ├── content-validator/        ← validation sub-agent
        └── gigachat-downloader/      ← parallel image download sub-agent
```

---

## Usage

Open Claude Code in the project directory and paste or reference your source material:

```
/eq-to-social

<article text or URL here>
```

Claude will run the full pipeline automatically:

1. Generate platform posts → saves `posts/YYYY-MM-DD-<slug>-social-content.json`
2. Humanize each `content` field via `/rumanizer`
3. Generate and download images for all three platforms in parallel
4. Run `content-validator` — stops if errors are found
5. Report the result; ask you if you want to publish to VK

To publish:

```
/publish-to-vk posts/2026-11-28-my-article-social-content.json
```

---

## Pipeline components

### Skills (invoked by Claude)

| Skill | Slash command | What it does |
|---|---|---|
| **eq-to-social** | `/eq-to-social` | Reads a source article, writes platform-specific drafts (Telegram/Dzen/VK), generates GigaChat image prompts, calls the MCP to generate images, and kicks off parallel image download sub-agents. |
| **rumanizer** | `/rumanizer` | Removes AI clichés, bureaucratic language, robotic cadence. Rewrites text to sound like a human expert. Respects per-platform emoji rules (1–2 for Telegram/Dzen, 2–4 for VK). |
| **publish-to-vk** | `/publish-to-vk <file>` | Reads credentials from `.env`, uploads the platform image, calls `wall.post`, writes a rotating debug log to `logs/publish-to-vk.log`. Never modifies the JSON or echoes the token. |

### Sub-agents (spawned automatically)

| Agent | Model | What it does |
|---|---|---|
| **content-validator** | Haiku | Validates the generated JSON: syntax, required fields, character limits per platform, source URL presence, Russian-language heuristic. Returns `ok: true/false` with an `errors` / `warnings` list. Blocks publishing if `ok: false`. |
| **gigachat-image-downloader** | Haiku | Downloads a single GigaChat image (UUID → Bearer token exchange → `curl`) and writes `image_filename` back into the JSON. Three instances run in **parallel**, one per platform. |

### Pipeline flow

```
Source material
    │
    ▼
/eq-to-social  ──────────────────────────────────────────────────┐
    │  generates drafts for Telegram / Dzen / VK                 │
    │  calls GigaChat MCP (sequential — API limit)               │
    │  spawns 3× gigachat-image-downloader (parallel)            │
    └──► posts/YYYY-MM-DD-slug-social-content.json               │
                                                                  │
/rumanizer  (applied to each platform's content field)           │
    │  removes AI patterns, fixes tone                            │
    └──► updates content fields in JSON                           │
                                                                  │
content-validator                                                  │
    │  checks syntax, field presence, length limits, language     │
    ├── ok: false → STOP, show errors to user                    │
    └── ok: true  → proceed                                       │
                                                                  │
/publish-to-vk (optional, explicit user request)                  │
    │  reads .env, uploads image, calls wall.post                 │
    └──► post live on VK                     ◄────────────────────┘
```

---

## Output JSON schema

```json
{
  "schema_version": "social-content/v1",
  "source": {
    "title": "Article title",
    "url": "https://...",
    "published_at": "YYYY-MM-DD"
  },
  "platforms": {
    "telegram": {
      "content": "Post text (1–2 emoji)",
      "image_prompt": "GigaChat prompt",
      "image_size": "1080x1080",
      "image_filename": "gigachat_abc12345.jpg"
    },
    "dzen": { "..." },
    "vk":   { "..." }
  }
}
```

Files are saved to `./posts/` with the naming convention `YYYY-MM-DD-<transliterated-slug>-social-content.json`.

---

## Security notes

- `.env` and `logs/` are in `.gitignore` — verify before every push with `git status`.
- The publish script logs only the **last 4 characters** of the VK token; the full token is never written anywhere.
- The GigaChat auth key lives in the MCP server env, not in the project `.env` — but the image-download agents read it from `.env` via `GIGACHAT_AUTH_KEY`. Keep both in sync.
- Generated images (`posts/*.jpg`) are excluded from git by default — add them deliberately if you want to track them.

---

## Contributing

Pull requests are welcome. If you add a new platform or skill, update `CLAUDE.md` and the relevant skill's `SKILL.md` to keep the pipeline contract in sync.

---

## Language versions

| Language | File |
|---|---|
| English | `README.md` (this file) |
| Russian | `README.ru.md` |

If you are part of the Russian-language EQ community and want to maintain or improve the Russian README, open a PR — the community benefits from both versions staying current.
