"""/email handler."""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from ..config import Settings
from ..services.email_check import check_email
from ..utils.formatting import kv

router = Router(name="email")


@router.message(Command("email", "e"))
async def on_email(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer("Формат: <code>/email user@example.com</code>")
        return
    email = command.args.strip().split()[0]

    status = await message.answer(f"Проверяю <code>{email}</code>…")
    report = await check_email(
        email,
        timeout=settings.http_timeout,
        hibp_api_key=settings.hibp_api_key,
    )

    items: list[tuple[str, object]] = [
        ("Адрес", report.email),
        ("Синтаксис", "OK" if report.valid_syntax else "невалидный"),
        ("Домен", report.domain),
        ("MX", ", ".join(report.mx_records) if report.mx_records else "нет"),
        ("Disposable", "да" if report.disposable else "нет"),
        ("Gravatar", "есть" if report.gravatar_exists else ("нет" if report.gravatar_exists is False else "?")),
    ]
    if report.gravatar_exists:
        items.append(("Gravatar URL", report.gravatar_url))

    if report.hibp_checked:
        if report.hibp_breaches:
            items.append(("HIBP утечки", ", ".join(report.hibp_breaches)))
        else:
            items.append(("HIBP", "в утечках не найден"))
    else:
        items.append(("HIBP", "не проверялось (нет ключа)"))

    if report.errors:
        items.append(("Ошибки", "; ".join(report.errors)))

    await status.edit_text(kv("Email OSINT", items), disable_web_page_preview=True)
