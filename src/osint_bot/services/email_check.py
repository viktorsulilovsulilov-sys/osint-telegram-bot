"""Email OSINT: syntax, DNS/MX, disposable detection, Gravatar, optional HIBP."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

import dns.asyncresolver
import dns.exception
import httpx

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

# Short built-in disposable list; updated from public sources at build time would be ideal.
_DISPOSABLE_DOMAINS = {
    "mailinator.com",
    "guerrillamail.com",
    "10minutemail.com",
    "tempmail.com",
    "temp-mail.org",
    "trashmail.com",
    "yopmail.com",
    "throwawaymail.com",
    "getnada.com",
    "maildrop.cc",
    "fakeinbox.com",
    "sharklasers.com",
    "discard.email",
    "dispostable.com",
}


@dataclass(slots=True)
class EmailReport:
    email: str
    valid_syntax: bool
    domain: str = ""
    mx_records: list[str] = field(default_factory=list)
    disposable: bool = False
    gravatar_url: str = ""
    gravatar_exists: bool | None = None
    hibp_breaches: list[str] = field(default_factory=list)
    hibp_checked: bool = False
    errors: list[str] = field(default_factory=list)


async def _resolve_mx(domain: str, timeout: float) -> list[str]:
    resolver = dns.asyncresolver.Resolver()
    resolver.lifetime = timeout
    resolver.timeout = timeout
    try:
        answers = await resolver.resolve(domain, "MX")
    except (dns.exception.DNSException, Exception):
        return []
    return sorted(str(r.exchange).rstrip(".") for r in answers)


def _gravatar_hash(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()


async def _gravatar_exists(client: httpx.AsyncClient, email: str) -> tuple[str, bool | None]:
    h = _gravatar_hash(email)
    url = f"https://gravatar.com/avatar/{h}?d=404&s=128"
    try:
        resp = await client.get(url, follow_redirects=True)
    except httpx.HTTPError:
        return url, None
    return url, resp.status_code == 200


async def _hibp_breaches(
    client: httpx.AsyncClient, email: str, api_key: str
) -> tuple[list[str], str | None]:
    url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{email}?truncateResponse=true"
    headers = {
        "hibp-api-key": api_key,
        "user-agent": "osint-telegram-bot",
        "accept": "application/json",
    }
    try:
        resp = await client.get(url, headers=headers)
    except httpx.HTTPError as exc:
        return [], type(exc).__name__
    if resp.status_code == 404:
        return [], None
    if resp.status_code == 200:
        data = resp.json()
        return [b.get("Name", "?") for b in data], None
    return [], f"HIBP HTTP {resp.status_code}"


async def check_email(
    email: str,
    *,
    timeout: float = 10.0,
    hibp_api_key: str = "",
) -> EmailReport:
    email = email.strip()
    report = EmailReport(email=email, valid_syntax=bool(_EMAIL_RE.match(email)))
    if not report.valid_syntax:
        report.errors.append("invalid email syntax")
        return report

    report.domain = email.rsplit("@", 1)[1].lower()
    report.disposable = report.domain in _DISPOSABLE_DOMAINS
    report.mx_records = await _resolve_mx(report.domain, timeout)

    async with httpx.AsyncClient(timeout=timeout) as client:
        report.gravatar_url, report.gravatar_exists = await _gravatar_exists(client, email)
        if hibp_api_key:
            report.hibp_checked = True
            breaches, err = await _hibp_breaches(client, email, hibp_api_key)
            report.hibp_breaches = breaches
            if err:
                report.errors.append(err)

    return report
