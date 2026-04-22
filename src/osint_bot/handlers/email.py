"""/email handler with SPF/DMARC/DKIM and WHOIS of mail domain."""

from __future__ import annotations

import asyncio

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from ..config import Settings
from ..services.dns_auth import check_email_auth
from ..services.email_check import check_email
from ..services.ip_domain import check_domain
from ..utils.formatting import kv

router = Router(name="email")


@router.message(Command("email", "e"))
async def on_email(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer("Формат: <code>/email user@example.com</code>")
        return
    email = command.args.strip().split()[0]

    status = await message.answer(f"Проверяю <code>{email}</code>…")

    base = await check_email(
        email, timeout=settings.http_timeout, hibp_api_key=settings.hibp_api_key
    )

    auth_task = (
        asyncio.create_task(check_email_auth(base.domain, timeout=settings.http_timeout))
        if base.domain
        else None
    )
    dom_task = (
        asyncio.create_task(
            check_domain(base.domain, timeout=settings.http_timeout, include_subdomains=False)
        )
        if base.domain
        else None
    )

    auth = await auth_task if auth_task else None
    dom = await dom_task if dom_task else None

    items: list[tuple[str, object]] = [
        ("Адрес", base.email),
        ("Синтаксис", "OK" if base.valid_syntax else "невалидный"),
        ("Домен", base.domain),
        ("MX", ", ".join(base.mx_records) if base.mx_records else "нет"),
        ("Disposable", "да" if base.disposable else "нет"),
        (
            "Gravatar",
            "есть" if base.gravatar_exists else ("нет" if base.gravatar_exists is False else "?"),
        ),
    ]
    if base.gravatar_exists:
        items.append(("Gravatar URL", base.gravatar_url))

    if base.hibp_checked:
        if base.hibp_breaches:
            items.append(("HIBP утечки", ", ".join(base.hibp_breaches)))
        else:
            items.append(("HIBP", "в утечках не найден"))
    else:
        items.append(("HIBP", "не проверялось (нет ключа)"))

    if auth:
        items.append(("SPF", auth.spf or "нет"))
        items.append(("DMARC", auth.dmarc or "нет"))
        if auth.dkim_selectors:
            items.append(
                ("DKIM", ", ".join(f"{s}: OK" for s in auth.dkim_selectors))
            )
        else:
            items.append(("DKIM", "селекторы по умолчанию не найдены"))

    if dom:
        w = dom.whois
        items.append(("Регистратор домена", w.get("registrar", "")))
        items.append(("Создан", w.get("creation_date", "")))
        items.append(("Истекает", w.get("expiration_date", "")))
        if dom.geo:
            items.append(("Страна (geo MX)", dom.geo.get("country", "")))
            items.append(("ASN", dom.geo.get("as", "")))

    if base.errors:
        items.append(("Ошибки", "; ".join(base.errors)))

    await status.edit_text(kv("Email OSINT", items), disable_web_page_preview=True)
