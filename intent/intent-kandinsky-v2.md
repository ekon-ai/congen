# INTENT: Connect and configure the MCP server for text/image generation via GigaChat (Kandinsky) v.2

## Rationale

This MCP allows Claude Code to:
- **Generate images** via GigaChat's built-in `text2image` function (Kandinsky);
- **Generate text** through GigaChat chat completions;
- **Inspect models, count tokens, check balance, and manage files** as auxiliary operations.

---

## MCP-server setup

### Option A — Official-style `@theyahia/gigachat-mcp` (recommended for Claude Code)

The npm package `@theyahia/gigachat-mcp` exposes **8 tools**, including `chat` and `generate_image` .

**Install for Claude Code:**

```bash
claude mcp add gigachat -e GIGACHAT_AUTH_KEY=<your_base64_key> -- npx -y @theyahia/gigachat-mcp
```

**Equivalent `mcp.json`:**

```json
{
  "mcpServers": {
    "gigachat": {
      "command": "npx",
      "args": ["-y", "@theyahia/gigachat-mcp"],
      "env": {
        "GIGACHAT_AUTH_KEY": "<your_base64_key>"
      }
    }
  }
}
```

### Option B — Image-focused alternative: `gigachat-image-mcp`

If you only need image generation and want explicit file-path outputs, consider `gigachat-image-mcp` by spolperim-lab. It saves generated JPGs to disk and returns the path, which Claude Code can then use in documents or presentations . It requires Node.js 20+ and the Russian Trusted CA certificate (`NODE_EXTRA_CA_CERTS`), because GigaChat API uses Ministry of Digital Development (Минцифры) certificates that Node.js does not trust by default .

### Certificate requirement

GigaChat API endpoints use TLS certificates issued by the Russian Ministry of Digital Development. If the MCP server fails with `SELF_SIGNED_CERT_IN_CHAIN` or similar, set:

```bash
NODE_EXTRA_CA_CERTS=/path/to/russian_trusted_root_ca.pem
```

Do **not** disable TLS verification in production; use the certificate instead .

---

## Authorization data

GigaChat uses an **Authorization Key** obtained in the GigaChat API project at `developers.sber.ru`.

### Format

The key is a **Base64-encoded string** of the form:

```
client_id:client_secret
```

### How to supply it

| Method | Variable / Parameter | Notes |
|---|---|---|
| MCP server (`@theyahia/gigachat-mcp`) | `GIGACHAT_AUTH_KEY` | Base64 of `client_id:client_secret`  |
| Python SDK (`gigachat`) | `credentials` or `GIGACHAT_CREDENTIALS` | Pass the same Authorization Key [citation:documentation] |
| Direct REST calls | `Authorization: Bearer <access_token>` | Obtain token via OAuth with the key first [citation:documentation] |

### Scope

The Authorization Key encodes the API scope: `GIGACHAT_API_PERS` (individuals), `GIGACHAT_API_B2B` (legal entities, prepaid), or `GIGACHAT_API_CORP` (legal entities, postpaid). If the SDK or MCP server needs an explicit scope, set `GIGACHAT_SCOPE` accordingly.

---

## Prompting for quality images

### How GigaChat handles image generation

GigaChat does **not** expose a raw Kandinsky prompt endpoint. Instead, it uses a **built-in function** called `text2image`. The model reads the conversation and decides whether to call `text2image` when `function_call: "auto"` is set [citation:documentation].

The response contains an `<img src="uuid" fuse="true"/>` tag; the actual JPG must be downloaded separately via `GET /files/{file_id}/content` [citation:documentation].

### The risk: GigaChat "paraphrases" your prompt

Because GigaChat is an LLM, it may **rewrite, translate, or stylize** your description before passing it to Kandinsky. This is desirable for creative tasks but **destructive** when you need precise control over composition, aspect ratio, text-in-image, or specific artistic references.

### How to pass a Kandinsky prompt without distortion

Use a **system message** that explicitly constrains GigaChat's behavior, and place the exact Kandinsky prompt in the **user message** with clear delimiters.

**Example prompt to Claude Code (which then calls the MCP `generate_image` tool):**

```
Use the generate_image tool with the following exact prompt. Do not modify, translate, 
or embellish it — pass it verbatim to GigaChat.

Kandinsky prompt:
---
A photorealistic portrait of a scientist in a laboratory, cyberpunk style, 
neon lighting, high resolution, aspect ratio 16:9, sharp focus, 
detailed skin texture, cinematic composition
---
```

**Underlying MCP call expectation:** the MCP server's `generate_image` tool accepts a prompt string. By instructing Claude Code to pass the prompt verbatim, you avoid Claude Code itself rewriting it. The MCP server then forwards the prompt to GigaChat's chat completions with `function_call: "auto"` [citation:documentation].

### Recommended prompt structure for Kandinsky quality

Use a **layered description** rather than a single sentence:

1. **Subject** — what is the main object?
2. **Action / pose** — what is happening?
3. **Setting** — background, environment, time of day.
4. **Style** — photorealism, oil painting, anime, cyberpunk, etc.
5. **Lighting** — neon, golden hour, studio softbox, dramatic chiaroscuro.
6. **Technical specifiers** — aspect ratio, resolution, depth of field.
7. **Negative prompt** (if supported by the MCP tool) — what to avoid.

**Example (structured, verbatim):**

```
Subject: an elderly astronomer
Action: leaning over a brass telescope, adjusting the lens
Setting: a cluttered observatory at night, star charts pinned to wooden walls
Style: oil painting in the style of Rembrandt, rich impasto texture
Lighting: warm candlelight from the left, cool moonlight from the window
Technical: aspect ratio 4:3, high detail, visible brushstrokes
Negative: no text, no watermark, no modern electronics
```

### System message for stylization (optional)

If you want GigaChat to adopt a consistent artistic persona (as shown in Sber's documentation with "Ты — Василий Кандинский"), you can prepend a system instruction. However, **for precise prompts, omit the persona** and use the constraint instruction above.

---

## Tool inventory (for reference)

`@theyahia/gigachat-mcp` v3.0.1 exposes :

| Tool | Purpose |
|---|---|
| `chat` | Text generation with dialog |
| `generate_image` | Image generation via GigaChat |
| `list_models` | Available GigaChat models |
| `embed_text` | Text embeddings |
| `get_token_count` | Token counting |
| `get_balance` | Remaining quota |
| `list_assistants` | Assistants list |
| `file_upload` | Upload file for multimodal processing |

---

## Quick checklist

- [ ] Obtain Authorization Key (Base64 `client_id:client_secret`) from `developers.sber.ru`.
- [ ] Install MCP server: `claude mcp add gigachat -e GIGACHAT_AUTH_KEY=<key> -- npx -y @theyahia/gigachat-mcp`.
- [ ] If TLS errors occur, configure `NODE_EXTRA_CA_CERTS` with the Russian Trusted Root CA.
- [ ] For precise image prompts, wrap the Kandinsky description in delimiters and instruct Claude Code to pass it **verbatim**.
- [ ] Use structured layers (subject → action → setting → style → lighting → technical) rather than single-sentence descriptions.