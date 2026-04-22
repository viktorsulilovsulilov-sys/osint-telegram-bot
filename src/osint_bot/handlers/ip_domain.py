"""/ip and /domain handlers."""

from __future__ import annotations

import io
import json

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, Message

from ..config import Settings
from ..services.ip_domain import check_domain, check_ip, is_ip
from ..utils.formatting import kv

router = Router(name="ip_domain")


@router.message(Command("ip"))
async def on_ip(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer("Формат: <code>/ip 8.8.8.8</code>")
        return
    ip = command.args.strip().split()[0]
    if not is_ip(ip):
        await message.answer("Невалидный IP-адрес.")
        return

    status = await message.answer(f"Проверяю <code>{ip}</code>…")
    report = await check_ip(ip, timeout=settings.http_timeout)

    g = report.geo
    items: list[tuple[str, object]] = [
        ("IP", report.ip),
        ("Reverse DNS", report.reverse),
        ("Страна", f"{g.get('country', '')} ({g.get('countryCode', '')})"),
        ("Регион", f"{g.get('regionName', '')}"),
        ("Город", g.get("city", "")),
        ("ZIP", g.get("zip", "")),
        ("Координаты", f"{g.get('lat', '')}, {g.get('lon', '')}" if g.get("lat") else ""),
        ("Таймзона", g.get("timezone", "")),
        ("ISP", g.get("isp", "")),
        ("Организация", g.get("org", "")),
        ("ASN", g.get("as", "")),
        ("Мобильная сеть", "да" if g.get("mobile") else "нет"),
        ("Прокси", "да" if g.get("proxy") else "нет"),
        ("Хостинг", "да" if g.get("hosting") else "нет"),
    ]
    if report.errors:
        items.append(("Ошибки", "; ".join(report.errors)))
    await status.edit_text(kv("IP OSINT", items), disable_web_page_preview=True)


@router.message(Command("domain", "d"))
async def on_domain(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer("Формат: <code>/domain example.com</code>")
        return
    domain = command.args.strip().split()[0].lower()

    status = await message.answer(f"Проверяю <code>{domain}</code>… (subdomains через crt.sh — до 30 сек)")
    report = await check_domain(domain, timeout=settings.http_timeout)

    g = report.geo
    w = report.whois
    items: list[tuple[str, object]] = [
        ("Домен", report.domain),
        ("A", ", ".join(report.resolved_ips) or "нет"),
        ("MX", ", ".join(report.mx) or "нет"),
        ("NS", ", ".join(report.ns) or "нет"),
        ("TXT", "; ".join(report.txt) or "нет"),
        ("Регистратор", w.get("registrar", "")),
        ("Создан", w.get("creation_date", "")),
        ("Истекает", w.get("expiration_date", "")),
        ("Страна (WHOIS)", w.get("country", "")),
        ("Организация (WHOIS)", w.get("org", "")),
        ("Страна (geo)", f"{g.get('country', '')} ({g.get('countryCode', '')})" if g else ""),
        ("ISP", g.get("isp", "") if g else ""),
        ("ASN", g.get("as", "") if g else ""),
        ("Поддоменов (crt.sh)", len(report.subdomains) if report.subdomains else 0),
    ]
    if report.errors:
        items.append(("Ошибки", "; ".join(report.errors)))

    await status.edit_text(kv("Domain OSINT", items), disable_web_page_preview=True)

    if report.subdomains:
        payload = {
            "domain": report.domain,
            "subdomains": report.subdomains,
            "resolved_ips": report.resolved_ips,
            "whois": report.whois,
        }
        buf = io.BytesIO(json.dumps(payload, ensure_ascii=False, indent=2, default=str).encode("utf-8"))
        await message.answer_document(
            BufferedInputFile(buf.getvalue(), filename=f"{report.domain}.json"),
            caption=f"Найдено {len(report.subdomains)} поддоменов (сертификат-прозрачность).",
        )
