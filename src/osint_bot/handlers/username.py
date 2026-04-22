"""/username handler."""

from __future__ import annotations

import io
import json
import re

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, Message

from ..config import Settings
from ..services.username_check import check_username
from ..utils.formatting import chunk_message

router = Router(name="username")

_VALID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


@router.message(Command("username", "u"))
async def on_username(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer("Формат: <code>/username &lt;nick&gt;</code>")
        return
    username = command.args.strip().split()[0]
    if not _VALID_RE.match(username):
        await message.answer("Недопустимый username. Разрешены A-Z, 0-9, точка, дефис, подчёркивание.")
        return

    status = await message.answer(f"Ищу <code>{username}</code> по сайтам… это займёт ~20–60 сек.")

    results = await check_username(
        username,
        concurrency=settings.username_concurrency,
        timeout=settings.http_timeout,
    )

    found = [r for r in results if r.status == "found"]
    errors = [r for r in results if r.status == "error"]
    skipped = [r for r in results if r.status == "skipped"]
    total = len(results)

    header = (
        f"<b>Username:</b> <code>{username}</code>\n"
        f"Проверено: {total} · найдено: {len(found)} · ошибок: {len(errors)} · пропущено: {len(skipped)}"
    )

    if not found:
        await status.edit_text(header + "\n\nНичего не найдено.")
        return

    lines = [f"• <a href=\"{r.url}\">{r.site}</a>" for r in found[: settings.inline_result_limit]]
    body = header + "\n\n<b>Найдено:</b>\n" + "\n".join(lines)
    if len(found) > settings.inline_result_limit:
        body += f"\n\n… ещё {len(found) - settings.inline_result_limit}. Полный список во вложении."

    try:
        await status.edit_text(body, disable_web_page_preview=True)
    except Exception:
        for chunk in chunk_message(body):
            await message.answer(chunk, disable_web_page_preview=True)

    # Always attach full machine-readable report for reproducibility.
    payload = {
        "username": username,
        "found": [{"site": r.site, "url": r.url} for r in found],
        "errors": [{"site": r.site, "detail": r.detail} for r in errors],
        "skipped": [{"site": r.site, "detail": r.detail} for r in skipped],
    }
    buf = io.BytesIO(json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
    await message.answer_document(
        BufferedInputFile(buf.getvalue(), filename=f"{username}.json"),
        caption=f"Полный отчёт ({len(found)} найдено из {total}).",
    )
