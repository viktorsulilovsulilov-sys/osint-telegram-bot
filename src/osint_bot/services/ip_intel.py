"""Extra IP intelligence: Shodan InternetDB (free), Tor exit list, AbuseIPDB (opt)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass(slots=True)
class IPIntelReport:
    ip: str
    shodan_hostnames: list[str] = field(default_factory=list)
    shodan_ports: list[int] = field(default_factory=list)
    shodan_cves: list[str] = field(default_factory=list)
    shodan_tags: list[str] = field(default_factory=list)
    tor_exit: bool = False
    abuse_confidence: int | None = None
    abuse_country: str = ""
    abuse_isp: str = ""
    abuse_usage: str = ""
    errors: list[str] = field(default_factory=list)


_TOR_LIST_URL = "https://check.torproject.org/torbulkexitlist"


async def _shodan_internetdb(client: httpx.AsyncClient, ip: str) -> dict[str, Any]:
    try:
        r = await client.get(f"https://internetdb.shodan.io/{ip}")
    except httpx.HTTPError as exc:
        return {"_error": type(exc).__name__}
    if r.status_code == 404:
        return {}
    if r.status_code != 200:
        return {"_error": f"HTTP {r.status_code}"}
    try:
        return r.json()
    except ValueError:
        return {}


async def _tor_exit(client: httpx.AsyncClient, ip: str) -> tuple[bool, str | None]:
    try:
        r = await client.get(_TOR_LIST_URL)
    except httpx.HTTPError as exc:
        return False, type(exc).__name__
    if r.status_code != 200:
        return False, f"HTTP {r.status_code}"
    ips = {line.strip() for line in r.text.splitlines() if line.strip() and not line.startswith("#")}
    return ip in ips, None


async def _abuseipdb(
    client: httpx.AsyncClient, ip: str, api_key: str
) -> tuple[dict[str, Any], str | None]:
    url = "https://api.abuseipdb.com/api/v2/check"
    headers = {"Key": api_key, "Accept": "application/json"}
    params = {"ipAddress": ip, "maxAgeInDays": "90"}
    try:
        r = await client.get(url, headers=headers, params=params)
    except httpx.HTTPError as exc:
        return {}, type(exc).__name__
    if r.status_code != 200:
        return {}, f"HTTP {r.status_code}"
    try:
        data = r.json().get("data", {})
    except ValueError:
        return {}, "bad json"
    return data if isinstance(data, dict) else {}, None


async def check_ip_intel(
    ip: str,
    *,
    timeout: float = 10.0,
    abuseipdb_key: str = "",
) -> IPIntelReport:
    report = IPIntelReport(ip=ip)
    async with httpx.AsyncClient(timeout=timeout) as client:
        shodan_task = asyncio.create_task(_shodan_internetdb(client, ip))
        tor_task = asyncio.create_task(_tor_exit(client, ip))
        abuse_task = (
            asyncio.create_task(_abuseipdb(client, ip, abuseipdb_key))
            if abuseipdb_key
            else None
        )

        shodan = await shodan_task
        if "_error" in shodan:
            report.errors.append(f"shodan: {shodan['_error']}")
        else:
            report.shodan_hostnames = list(shodan.get("hostnames") or [])
            report.shodan_ports = list(shodan.get("ports") or [])
            report.shodan_cves = list(shodan.get("vulns") or [])
            report.shodan_tags = list(shodan.get("tags") or [])

        is_tor, tor_err = await tor_task
        report.tor_exit = is_tor
        if tor_err:
            report.errors.append(f"tor: {tor_err}")

        if abuse_task is not None:
            abuse, abuse_err = await abuse_task
            if abuse_err:
                report.errors.append(f"abuseipdb: {abuse_err}")
            else:
                report.abuse_confidence = abuse.get("abuseConfidenceScore")
                report.abuse_country = abuse.get("countryCode") or ""
                report.abuse_isp = abuse.get("isp") or ""
                report.abuse_usage = abuse.get("usageType") or ""

    return report
