"""IP / domain OSINT: ip-api geolocation, DNS, WHOIS, crt.sh subdomains."""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass, field
from typing import Any

import dns.asyncresolver
import dns.exception
import httpx
import tldextract
import whois  # python-whois


@dataclass(slots=True)
class IPReport:
    ip: str
    geo: dict[str, Any] = field(default_factory=dict)
    reverse: str = ""
    errors: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DomainReport:
    domain: str
    resolved_ips: list[str] = field(default_factory=list)
    mx: list[str] = field(default_factory=list)
    ns: list[str] = field(default_factory=list)
    txt: list[str] = field(default_factory=list)
    whois: dict[str, Any] = field(default_factory=dict)
    subdomains: list[str] = field(default_factory=list)
    geo: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


def is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


async def _geo_ip_api(client: httpx.AsyncClient, target: str) -> dict[str, Any]:
    url = f"http://ip-api.com/json/{target}"
    params = {"fields": "status,message,country,countryCode,region,regionName,city,zip,lat,lon,timezone,isp,org,as,asname,reverse,mobile,proxy,hosting,query"}
    try:
        resp = await client.get(url, params=params)
        data = resp.json()
    except (httpx.HTTPError, ValueError):
        return {}
    if isinstance(data, dict) and data.get("status") == "success":
        return data
    return {}


async def _reverse_dns(ip: str, timeout: float) -> str:
    try:
        import asyncio

        loop = asyncio.get_running_loop()
        host, _aliases, _ = await asyncio.wait_for(
            loop.run_in_executor(None, socket.gethostbyaddr, ip), timeout=timeout
        )
        return host
    except (OSError, TimeoutError):
        return ""


async def _resolve_records(domain: str, rtype: str, timeout: float) -> list[str]:
    resolver = dns.asyncresolver.Resolver()
    resolver.lifetime = timeout
    resolver.timeout = timeout
    try:
        answers = await resolver.resolve(domain, rtype)
    except (dns.exception.DNSException, Exception):
        return []
    return [r.to_text().strip('"') for r in answers]


async def _crt_sh_subdomains(client: httpx.AsyncClient, domain: str) -> list[str]:
    url = "https://crt.sh/"
    params = {"q": f"%.{domain}", "output": "json"}
    try:
        resp = await client.get(url, params=params, timeout=30)
        if resp.status_code != 200:
            return []
        data = resp.json()
    except (httpx.HTTPError, ValueError):
        return []

    subs: set[str] = set()
    for entry in data:
        names = entry.get("name_value", "")
        for n in names.splitlines():
            n = n.strip().lower().lstrip("*.")
            if n and (n == domain or n.endswith("." + domain)):
                subs.add(n)
    return sorted(subs)


def _whois_lookup(domain: str) -> dict[str, Any]:
    try:
        w = whois.whois(domain)
    except Exception as exc:
        return {"_error": f"{type(exc).__name__}: {exc}"}

    def _norm(v: Any) -> Any:
        if isinstance(v, list):
            return [str(x) for x in v if x is not None]
        if v is None:
            return None
        return str(v)

    fields = [
        "domain_name",
        "registrar",
        "creation_date",
        "expiration_date",
        "updated_date",
        "name_servers",
        "status",
        "emails",
        "org",
        "country",
    ]
    return {f: _norm(w.get(f)) for f in fields if w.get(f) is not None}


async def check_ip(ip: str, *, timeout: float = 10.0) -> IPReport:
    report = IPReport(ip=ip)
    async with httpx.AsyncClient(timeout=timeout) as client:
        report.geo = await _geo_ip_api(client, ip)
    report.reverse = await _reverse_dns(ip, timeout)
    return report


async def check_domain(
    domain: str,
    *,
    timeout: float = 10.0,
    include_subdomains: bool = True,
) -> DomainReport:
    ext = tldextract.extract(domain)
    root = ".".join(p for p in [ext.domain, ext.suffix] if p)
    target = domain if ext.subdomain else root

    report = DomainReport(domain=target)
    report.resolved_ips = await _resolve_records(target, "A", timeout)
    report.mx = await _resolve_records(target, "MX", timeout)
    report.ns = await _resolve_records(target, "NS", timeout)
    report.txt = await _resolve_records(target, "TXT", timeout)
    report.whois = _whois_lookup(root or target)

    async with httpx.AsyncClient(timeout=timeout) as client:
        if report.resolved_ips:
            report.geo = await _geo_ip_api(client, report.resolved_ips[0])
        if include_subdomains:
            report.subdomains = await _crt_sh_subdomains(client, root or target)

    return report
