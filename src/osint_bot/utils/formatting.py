"""Message/formatting helpers."""

from __future__ import annotations

import html
from collections.abc import Iterable


def escape(text: str) -> str:
    return html.escape(str(text), quote=False)


def bullet_list(items: Iterable[str]) -> str:
    return "\n".join(f"• {i}" for i in items)


def kv(title: str, items: Iterable[tuple[str, object]]) -> str:
    lines = [f"<b>{escape(title)}</b>"]
    for k, v in items:
        if v is None or v == "":
            continue
        lines.append(f"<b>{escape(k)}:</b> {escape(str(v))}")
    return "\n".join(lines)


def chunk_message(text: str, limit: int = 3800) -> list[str]:
    """Split text into Telegram-safe chunks (<4096 chars) at newline boundaries."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    buf: list[str] = []
    size = 0
    for line in text.split("\n"):
        line_len = len(line) + 1
        if size + line_len > limit and buf:
            chunks.append("\n".join(buf))
            buf = [line]
            size = line_len
        else:
            buf.append(line)
            size += line_len
    if buf:
        chunks.append("\n".join(buf))
    return chunks
