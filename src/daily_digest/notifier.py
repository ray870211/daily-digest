"""Send notifications to Discord via webhook."""

from __future__ import annotations

import httpx

DISCORD_MAX_LENGTH = 2000


def send_discord(webhook_url: str, text: str):
    """Post text to a Discord webhook, splitting if over 2000 chars."""
    chunks = _split_message(text)
    for chunk in chunks:
        resp = httpx.post(
            webhook_url,
            json={"content": chunk},
            timeout=30,
        )
        resp.raise_for_status()


def _split_message(text: str) -> list[str]:
    """Split text into chunks that fit Discord's 2000-char limit."""
    if len(text) <= DISCORD_MAX_LENGTH:
        return [text]

    chunks = []
    while text:
        if len(text) <= DISCORD_MAX_LENGTH:
            chunks.append(text)
            break
        # Try to split at a newline
        split_at = text.rfind("\n", 0, DISCORD_MAX_LENGTH)
        if split_at == -1:
            split_at = DISCORD_MAX_LENGTH
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return chunks
