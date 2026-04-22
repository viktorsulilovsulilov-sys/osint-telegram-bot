"""/phone handler."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from ..config import Settings
from ..services.phone_check import check_phone
from ..utils.formatting import kv

router = Router(name="phone")


@router.message(Command("phone", "p"))
async def on_phone(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer(
            "Формат: <code>/phone +14155552671</code>\n"
            "Указывай номер в международном формате (с '+')."
        )
        return
    raw = command.args.strip().split()[0]

    status = await message.answer(f"Разбираю <code>{raw}</code>…")
    report = await check_phone(
        raw,
        timeout=settings.http_timeout,
        numverify_api_key=settings.numverify_api_key,
    )

    if not report.valid:
        await status.edit_text(
            f"Номер невалиден. {'; '.join(report.errors) if report.errors else ''}"
        )
        return

    items: list[tuple[str, object]] = [
        ("E.164", report.e164),
        ("Международный", report.international),
        ("Национальный", report.national),
        ("Код страны", f"+{report.country_code}"),
        ("Регион", report.region),
        ("Локация", report.location),
        ("Оператор", report.carrier),
        ("Тип линии", report.line_type),
        ("Часовые пояса", ", ".join(report.timezones)),
    ]
    if report.numverify:
        nv = report.numverify
        items.append(("NumVerify carrier", nv.get("carrier", "")))
        items.append(("NumVerify line_type", nv.get("line_type", "")))
        items.append(("NumVerify location", nv.get("location", "")))

    if report.errors:
        items.append(("Ошибки", "; ".join(report.errors)))

    await status.edit_text(kv("Phone OSINT", items), disable_web_page_preview=True)
