"""Email authentication DNS records: SPF, DMARC, DKIM."""

from __future__ import annotations

from dataclasses import dataclass, field

import dns.asyncresolver
import dns.exception

_COMMON_DKIM_SELECTORS = [
    "default",
    "google",
    "selector1",
    "selector2",
    "k1",
    "mail",
    "dkim",
    "s1",
    "s2",
    "mandrill",
    "mailgun",
    "amazonses",
]


@dataclass(slots=True)
class EmailAuthReport:
    domain: str
    spf: str = ""
    dmarc: str = ""
    dkim_selectors: dict[str, str] = field(default_factory=dict)


async def _resolve_txt(name: str, timeout: float) -> list[str]:
    resolver = dns.asyncresolver.Resolver()
    resolver.lifetime = timeout
    resolver.timeout = timeout
    try:
        answers = await resolver.resolve(name, "TXT")
    except (dns.exception.DNSException, Exception):
        return []
    out: list[str] = []
    for r in answers:
        parts = [p.decode("utf-8", errors="replace") for p in r.strings]
        out.append("".join(parts))
    return out


async def check_email_auth(domain: str, *, timeout: float = 5.0) -> EmailAuthReport:
    report = EmailAuthReport(domain=domain)

    spf_txt = await _resolve_txt(domain, timeout)
    for t in spf_txt:
        if t.lower().startswith("v=spf1"):
            report.spf = t
            break

    dmarc_txt = await _resolve_txt(f"_dmarc.{domain}", timeout)
    for t in dmarc_txt:
        if t.lower().startswith("v=dmarc1"):
            report.dmarc = t
            break

    for sel in _COMMON_DKIM_SELECTORS:
        txt = await _resolve_txt(f"{sel}._domainkey.{domain}", timeout)
        for t in txt:
            if "p=" in t or "v=DKIM1" in t.upper():
                report.dkim_selectors[sel] = t[:120] + "…" if len(t) > 120 else t
                break

    return report
