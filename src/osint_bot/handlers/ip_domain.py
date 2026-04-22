"""/ip and /domain handlers (extended)."""

from __future__ import annotations

import asyncio
import io
import json

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, Message

from ..config import Settings
from ..services.ip_domain import check_domain, check_ip, is_ip
from ..services.ip_intel import check_ip_intel
from ..services.web_intel import check_web_intel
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

    base_task = asyncio.create_task(check_ip(ip, timeout=settings.http_timeout))
    intel_task = asyncio.create_task(
        check_ip_intel(
            ip, timeout=settings.http_timeout, abuseipdb_key=settings.abuseipdb_api_key
        )
    )
    base = await base_task
    intel = await intel_task

    g = base.geo
    items: list[tuple[str, object]] = [
        ("IP", base.ip),
        ("Reverse DNS", base.reverse),
        ("Страна", f"{g.get('country', '')} ({g.get('countryCode', '')})"),
        ("Регион", g.get("regionName", "")),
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
        (
            "Открытые порты (Shodan InternetDB)",
            ", ".join(map(str, intel.shodan_ports)) if intel.shodan_ports else "нет/неизв.",
        ),
        (
            "Hostnames (Shodan)",
            ", ".join(intel.shodan_hostnames) if intel.shodan_hostnames else "",
        ),
        ("CVE (Shodan)", ", ".join(intel.shodan_cves) if intel.shodan_cves else ""),
        ("Теги (Shodan)", ", ".join(intel.shodan_tags) if intel.shodan_tags else ""),
        ("Tor exit node", "ДА" if intel.tor_exit else "нет"),
    ]
    if intel.abuse_confidence is not None:
        items.append(("AbuseIPDB score", f"{intel.abuse_confidence}/100"))
        items.append(("AbuseIPDB usage", intel.abuse_usage))
    else:
        items.append(("AbuseIPDB", "не проверялось (нет ключа)"))

    if base.errors or intel.errors:
        items.append(("Ошибки", "; ".join([*base.errors, *intel.errors])))
    await status.edit_text(kv("IP OSINT", items), disable_web_page_preview=True)


@router.message(Command("domain", "d"))
async def on_domain(message: Message, command: CommandObject, settings: Settings) -> None:
    if not command.args:
        await message.answer("Формат: <code>/domain example.com</code>")
        return
    domain = command.args.strip().split()[0].lower()

    status = await message.answer(
        f"Проверяю <code>{domain}</code>… (WHOIS + crt.sh + SSL + headers + Wayback — до 30 сек)"
    )

    dom_task = asyncio.create_task(check_domain(domain, timeout=settings.http_timeout))
    web_task = asyncio.create_task(check_web_intel(domain, timeout=settings.http_timeout))
    report = await dom_task
    web = await web_task

    g = report.geo
    w = report.whois
    ssl = web.ssl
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
        ("HTTP статус", web.status_code or ""),
        ("Финальный URL", web.final_url),
        ("Server header", web.server),
        ("Технологии", ", ".join(web.technologies) if web.technologies else "—"),
    ]
    if ssl:
        items.extend([
            ("SSL issuer", ssl.issuer),
            ("SSL subject", ssl.subject),
            ("SSL действителен до", ssl.not_after),
            ("SSL осталось дней", ssl.days_remaining),
            ("SSL SAN", ", ".join(ssl.san[:5]) + (f" (+{len(ssl.san) - 5})" if len(ssl.san) > 5 else "")),
            ("TLS версия", ssl.version),
        ])
    if web.security_headers or web.missing_security_headers:
        items.append(("Security headers", ", ".join(sorted(web.security_headers))))
        items.append(("Отсутствуют", ", ".join(web.missing_security_headers)))

    if web.wayback_count:
        items.extend([
            ("Wayback первое фото", web.wayback_first),
            ("Wayback последнее", web.wayback_last),
            ("Wayback снимков", web.wayback_count),
        ])

    all_errors = [*report.errors, *web.errors]
    if all_errors:
        items.append(("Ошибки", "; ".join(all_errors)))

    await status.edit_text(kv("Domain OSINT", items), disable_web_page_preview=True)

    if report.subdomains:
        payload = {
            "domain": report.domain,
            "subdomains": report.subdomains,
            "resolved_ips": report.resolved_ips,
            "whois": report.whois,
            "security_headers": web.security_headers,
            "technologies": web.technologies,
        }
        buf = io.BytesIO(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str).encode("utf-8")
        )
        await message.answer_document(
            BufferedInputFile(buf.getvalue(), filename=f"{report.domain}.json"),
            caption=f"Найдено {len(report.subdomains)} поддоменов (certificate transparency).",
        )
