"""/username and /uvariants handlers."""

from __future__ import annotations

import asyncio
import contextlib
import io
import json
import re
import time

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, Message

from ..config import Settings
from ..services.username_check import SiteResult, check_username, load_sites
from ..utils.formatting import chunk_message
from ..utils.variants import variations

router = Router(name="username")

_VALID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


async def _progress_pump(
    status_msg: Message,
    header: str,
    queue: asyncio.Queue[SiteResult],
    total: int,
    done_event: asyncio.Event,
) -> None:
    done = found = errors = 0
    last_edit = 0.0
    last_text = ""
    try:
        while not (done_event.is_set() and queue.empty()):
            try:
                r = await asyncio.wait_for(queue.get(), timeout=1.0)
                done += 1
                if r.status == "found":
                    found += 1
                elif r.status == "error":
                    errors += 1
            except TimeoutError:
                pass
            now = time.monotonic()
            if now - last_edit > 2.5 or done == total:
                pct = int(done * 100 / total) if total else 0
                bar = "▰" * (pct // 5) + "▱" * (20 - pct // 5)
                text = f"{header}\n<code>{bar}</code> {pct}%  {done}/{total}  ✓{found}  ⚠{errors}"
                if text != last_text:
                    with contextlib.suppress(Exception):
                        await status_msg.edit_text(text)
                    last_text = text
                    last_edit = now
    except asyncio.CancelledError:
        return


async def _scan(
    message: Message,
    settings: Settings,
    username: str,
    *,
    header_extra: str = "",
) -> list[SiteResult]:
    sites = load_sites()
    total = len(sites)
    header = (
        f"<b>Username:</b> <code>{username}</code>{header_extra}\n"
        f"Сайтов в базе: {total}"
    )
    status = await message.answer(header + "\nЗапускаю…")

    queue: asyncio.Queue[SiteResult] = asyncio.Queue()
    done_event = asyncio.Event()
    pump = asyncio.create_task(_progress_pump(status, header, queue, total, done_event))

    try:
        results = await check_username(
            username,
            concurrency=settings.username_concurrency,
            timeout=settings.http_timeout,
            sites=sites,
            on_progress=queue,
        )
    finally:
        done_event.set()
        await pump

    found = [r for r in results if r.status == "found"]
    errors = [r for r in results if r.status == "error"]
    skipped = [r for r in results if r.status == "skipped"]

    summary = (
        f"<b>Username:</b> <code>{username}</code>{header_extra}\n"
        f"Проверено: {total} · найдено: <b>{len(found)}</b> · "
        f"ошибок: {len(errors)} · пропущено: {len(skipped)}"
    )
    if not found:
        with contextlib.suppress(Exception):
            await status.edit_text(summary + "\n\nНичего не найдено.")
        return results

    lines = [f'• <a href="{r.url}">{r.site}</a>' for r in found[: settings.inline_result_limit]]
    body = summary + "\n\n<b>Найдено:</b>\n" + "\n".join(lines)
    if len(found) > settings.inline_result_limit:
        body += f"\n\n… ещё {len(found) - settings.inline_result_limit}. Полный список во вложении."
    try:
        await status.edit_text(body, disable_web_page_preview=True)
    except Exception:
        for chunk in chunk_message(body):
            await message.answer(chunk, disable_web_page_preview=True)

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
    return results


@router.message(Command("username", "u"))
async def on_username(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer(
            "Формат: <code>/username &lt;nick&gt;</code>\n"
            "Варианты: <code>/uvariants &lt;nick&gt;</code> — проверяет также <code>nick1</code>, "
            "<code>nick_</code>, <code>the_nick</code> и другие типичные вариации."
        )
        return
    username = command.args.strip().split()[0]
    if not _VALID_RE.match(username):
        await message.answer(
            "Недопустимый username. Разрешены A-Z, 0-9, точка, дефис, подчёркивание."
        )
        return
    await _scan(message, settings, username)


@router.message(Command("uvariants", "uv"))
async def on_uvariants(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer("Формат: <code>/uvariants &lt;nick&gt;</code>")
        return
    username = command.args.strip().split()[0]
    if not _VALID_RE.match(username):
        await message.answer("Недопустимый username.")
        return

    variants_list = variations(username, limit=15)
    await message.answer(
        f"Проверяю <b>{len(variants_list)}</b> вариаций для <code>{username}</code>: "
        + ", ".join(f"<code>{v}</code>" for v in variants_list)
    )
    # Summary aggregator
    aggregate: dict[str, list[tuple[str, str]]] = {}
    for v in variants_list:
        results = await _scan(message, settings, v, header_extra=" (variant)")
        found = [(r.site, r.url) for r in results if r.status == "found"]
        if found:
            aggregate[v] = found

    if aggregate:
        lines = [f"<b>Итог по вариациям:</b> всего {len(aggregate)} ник(ов) с попаданиями"]
        for v, hits in aggregate.items():
            lines.append(f"• <code>{v}</code> — {len(hits)} сайт(ов)")
        await message.answer("\n".join(lines))
    else:
        await message.answer("Ни по одной из вариаций ничего не найдено.")
