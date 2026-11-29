#!/usr/bin/env python3
"""Publish a VK post from a social-content JSON file.

Usage:
    python3 publish.py posts/<filename>.json
"""

import json
import logging
import logging.handlers
import os
import sys
from pathlib import Path

import requests

# Project root: .claude/skills/publish-to-vk/publish.py → 3 parents up
PROJECT_ROOT = Path(__file__).resolve().parents[3]
LOG_PATH = str(PROJECT_ROOT / "logs" / "publish-to-vk.log")

VK_API_BASE = "https://api.vk.com/method"
VK_VERSION = "5.199"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_env(path: Path) -> dict:
    """Minimal KEY=VALUE parser; never touches os.environ."""
    env = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key:
                env[key] = val
    return env


def _setup_logging() -> logging.Logger:
    logs_dir = PROJECT_ROOT / "logs"
    logs_dir.mkdir(exist_ok=True)

    logger = logging.getLogger("publish-to-vk")
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s %(levelname)-8s %(message)s")

        fh = logging.handlers.RotatingFileHandler(
            LOG_PATH, maxBytes=1_048_576, backupCount=3, encoding="utf-8"
        )
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        logger.addHandler(fh)

        level_name = os.environ.get("PUBLISH_TO_VK_LOG_LEVEL", "WARNING").upper()
        console_level = getattr(logging, level_name, logging.WARNING)
        ch = logging.StreamHandler(sys.stderr)
        ch.setLevel(console_level)
        ch.setFormatter(fmt)
        logger.addHandler(ch)

    return logger


def _result(logger: logging.Logger, **kwargs) -> None:
    """Print structured JSON result to stdout and exit."""
    kwargs.setdefault("log_path", LOG_PATH)
    print(json.dumps(kwargs, ensure_ascii=False))
    sys.exit(0)


def vk_call(logger: logging.Logger, method: str, token: str, **params) -> dict:
    """POST to VK API; one retry on timeout; raises on other errors."""
    url = f"{VK_API_BASE}/{method}"
    payload = {"access_token": token, "v": VK_VERSION, **params}
    logged_keys = [k for k in payload if k != "access_token"]
    logger.info("VK → %s  params=%s", method, logged_keys)

    for attempt in range(2):
        try:
            resp = requests.post(url, data=payload, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            if "error" in data:
                logger.error(
                    "VK ← %s  error_code=%s  error_msg=%s",
                    method,
                    data["error"].get("error_code"),
                    str(data["error"].get("error_msg", "")).replace(token, "[REDACTED]"),
                )
            else:
                logger.info("VK ← %s  ok", method)
            return data
        except requests.Timeout:
            if attempt == 0:
                logger.warning("VK timeout on %s, retrying once", method)
                continue
            logger.exception("VK timeout on %s after retry", method)
            raise
        except Exception:
            logger.exception("VK call failed: %s", method)
            raise

    raise RuntimeError("unreachable")  # pragma: no cover


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    logger = _setup_logging()

    if len(sys.argv) < 2:
        _result(logger, ok=False, error_msg="Usage: publish.py <json_file>")

    # ------------------------------------------------------------------
    # Step 0: load credentials
    # ------------------------------------------------------------------
    env_file = PROJECT_ROOT / ".env"
    if not env_file.exists():
        _result(
            logger,
            ok=False,
            error_msg="Missing .env — copy .env.example and set VK_ACCESS_TOKEN and VK_GROUP_ID",
        )

    env = _parse_env(env_file)
    token = env.get("VK_ACCESS_TOKEN", "").strip()
    group_id = env.get("VK_GROUP_ID", "").strip()

    if not token:
        _result(logger, ok=False, error_msg="Missing VK_ACCESS_TOKEN")
    if not group_id:
        _result(logger, ok=False, error_msg="Missing VK_GROUP_ID")

    logger.info("Token fingerprint: ...%s", token[-4:])

    # ------------------------------------------------------------------
    # Step 1: read and validate JSON
    # ------------------------------------------------------------------
    json_arg = Path(sys.argv[1])
    json_path = json_arg if json_arg.is_absolute() else PROJECT_ROOT / json_arg

    try:
        with open(json_path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        _result(logger, ok=False, error_msg=f"File not found: {json_path}")
    except json.JSONDecodeError as exc:
        _result(logger, ok=False, error_msg=f"Invalid JSON: {exc}")

    vk_data = data.get("platforms", {}).get("vk", {})
    content = vk_data.get("content", "").strip()
    image_filename = vk_data.get("image_filename", "")

    logger.info("Publishing from %s", json_path.name)

    if not content:
        _result(logger, ok=False, error_msg="platforms.vk.content is empty")

    # ------------------------------------------------------------------
    # Step 2: image upload (optional)
    # ------------------------------------------------------------------
    attachment = None

    if image_filename:
        image_path = PROJECT_ROOT / "posts" / image_filename
        if not image_path.exists():
            logger.warning("Image not found: %s — publishing without attachment", image_path)
        else:
            try:
                # 2a: get upload server (community token; group_id is implicit)
                resp_server = vk_call(logger, "photos.getWallUploadServer", token)
            except Exception:
                logger.exception("photos.getWallUploadServer failed")
                _result(logger, ok=False, error_msg="Image upload failed — see log_path")

            if "error" in resp_server:
                err = resp_server["error"]
                if err.get("error_code") == 27:
                    logger.warning(
                        "photos.getWallUploadServer requires 'photos' scope "
                        "— regenerate community token with Photos permission. "
                        "Publishing text only."
                    )
                    # fall through to wall.post without attachment
                else:
                    _result(
                        logger,
                        ok=False,
                        error_code=err.get("error_code"),
                        error_msg=str(err.get("error_msg", "")).replace(token, "[REDACTED]"),
                    )
            else:
                try:
                    upload_url = resp_server["response"]["upload_url"]

                    # 2b: multipart upload to VK storage
                    logger.info("Uploading %s", image_filename)
                    with open(image_path, "rb") as img_f:
                        up = requests.post(upload_url, files={"photo": img_f}, timeout=60)
                    up.raise_for_status()
                    up_data = up.json()
                    logger.info("Image uploaded to VK storage")

                    # 2c: save photo
                    resp_save = vk_call(
                        logger,
                        "photos.saveWallPhoto",
                        token,
                        photo=up_data.get("photo"),
                        server=up_data.get("server"),
                        hash=up_data.get("hash"),
                    )
                    if "error" in resp_save:
                        err = resp_save["error"]
                        _result(
                            logger,
                            ok=False,
                            error_code=err.get("error_code"),
                            error_msg=str(err.get("error_msg", "")).replace(token, "[REDACTED]"),
                        )

                    photo = resp_save["response"][0]
                    attachment = f"photo{photo['owner_id']}_{photo['id']}"
                    logger.info("Attachment: %s", attachment)

                except Exception:
                    logger.exception("Image upload failed")
                    _result(logger, ok=False, error_msg="Image upload failed — see log_path")

    # ------------------------------------------------------------------
    # Step 3: wall.post
    # ------------------------------------------------------------------
    post_params: dict = {
        "message": content,
        "owner_id": -int(group_id),
    }
    if attachment:
        post_params["attachments"] = attachment

    try:
        resp_post = vk_call(logger, "wall.post", token, **post_params)
    except Exception:
        logger.exception("wall.post failed")
        _result(logger, ok=False, error_msg="wall.post failed — see log_path")

    if "error" in resp_post:
        err = resp_post["error"]
        _result(
            logger,
            ok=False,
            error_code=err.get("error_code"),
            error_msg=str(err.get("error_msg", "")).replace(token, "[REDACTED]"),
        )

    post_id = resp_post["response"]["post_id"]
    logger.info("Published successfully: post_id=%s", post_id)
    _result(logger, ok=True, post_id=post_id)


if __name__ == "__main__":
    main()
