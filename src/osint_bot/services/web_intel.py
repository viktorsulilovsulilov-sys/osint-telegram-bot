"""Web intelligence: SSL cert, security headers, tech fingerprinting, Wayback."""

from __future__ import annotations

import asyncio
import re
import socket
import ssl
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx

_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)

_SECURITY_HEADERS = [
    "strict-transport-security",
    "content-security-policy",
    "x-frame-options",
    "x-content-type-options",
    "referrer-policy",
    "permissions-policy",
    "cross-origin-opener-policy",
    "cross-origin-resource-policy",
    "x-xss-protection",
]

# Simple signatures: (tech name, header/body pattern).
_TECH_HEADER_SIGNS = {
    "cloudflare": ("server", r"cloudflare"),
    "nginx": ("server", r"nginx"),
    "apache": ("server", r"apache"),
    "litespeed": ("server", r"litespeed"),
    "iis": ("server", r"iis"),
    "vercel": ("server", r"vercel|now"),
    "netlify": ("server", r"netlify"),
    "amazon": ("server", r"amazons3|amazon"),
    "wordpress": ("x-powered-by", r"wp-|wordpress"),
    "php": ("x-powered-by", r"php"),
    "asp.net": ("x-powered-by", r"asp\.net"),
    "express": ("x-powered-by", r"express"),
}

_TECH_BODY_SIGNS = {
    "wordpress": re.compile(r"/wp-content/|wp-includes", re.I),
    "drupal": re.compile(r'name="generator"\s+content="Drupal', re.I),
    "joomla": re.compile(r'name="generator"\s+content="Joomla', re.I),
    "react": re.compile(r'__NEXT_DATA__|data-reactroot|id="__next"'),
    "vue": re.compile(r'data-v-[a-f0-9]{8}'),
    "angular": re.compile(r'ng-version=|ng-app='),
    "shopify": re.compile(r"cdn\.shopify\.com|shopify\.min\.js"),
    "squarespace": re.compile(r"static\.squarespace\.com"),
    "bootstrap": re.compile(r"bootstrap(\.min)?\.(css|js)", re.I),
    "jquery": re.compile(r"jquery(-\d|\.min|\.)", re.I),
    "ga": re.compile(r"google-analytics\.com|gtag\(|ga\(", re.I),
    "cloudflare-js": re.compile(r"cloudflareinsights|__cf", re.I),
}


@dataclass(slots=True)
class SSLInfo:
    subject: str = ""
    issuer: str = ""
    not_before: str = ""
    not_after: str = ""
    days_remaining: int = 0
    san: list[str] = field(default_factory=list)
    version: str = ""


@dataclass(slots=True)
class WebIntelReport:
    host: str
    ssl: SSLInfo | None = None
    status_code: int = 0
    final_url: str = ""
    security_headers: dict[str, str] = field(default_factory=dict)
    missing_security_headers: list[str] = field(default_factory=list)
    server: str = ""
    technologies: list[str] = field(default_factory=list)
    wayback_first: str = ""
    wayback_last: str = ""
    wayback_count: int = 0
    errors: list[str] = field(default_factory=list)


def _fetch_ssl(host: str, timeout: float) -> SSLInfo | None:
    ctx = ssl.create_default_context()
    cert: dict[str, Any]
    try:
        with (
            socket.create_connection((host, 443), timeout=timeout) as sock,
            ctx.wrap_socket(sock, server_hostname=host) as ssock,
        ):
            cert = dict(ssock.getpeercert() or {})
            info = SSLInfo()
            info.version = ssock.version() or ""
    except (OSError, ssl.SSLError, socket.gaierror, TimeoutError):
        return None

    def _flatten(items: Any) -> str:
        try:
            return ", ".join("=".join(x) for pair in items for x in pair)
        except (TypeError, ValueError):
            return str(items)

    info.subject = _flatten(cert.get("subject", ()))
    info.issuer = _flatten(cert.get("issuer", ()))
    info.not_before = str(cert.get("notBefore", ""))
    info.not_after = str(cert.get("notAfter", ""))
    san = cert.get("subjectAltName", ()) or ()
    info.san = [str(v) for (t, v) in san if t == "DNS"]
    try:
        expires = datetime.strptime(info.not_after, "%b %d %H:%M:%S %Y %Z")
        info.days_remaining = (expires - datetime.utcnow()).days
    except (ValueError, TypeError):
        info.days_remaining = 0
    return info


async def _wayback(client: httpx.AsyncClient, host: str) -> tuple[str, str, int]:
    url = "https://web.archive.org/cdx/search/cdx"
    params = {"url": host, "output": "json", "limit": "1", "filter": "statuscode:200"}
    try:
        r = await client.get(url, params=params, timeout=15)
        r2 = await client.get(url, params={"url": host, "output": "json", "limit": "-1", "filter": "statuscode:200"}, timeout=15)
    except httpx.HTTPError:
        return "", "", 0
    first = last = ""
    if r.status_code == 200:
        try:
            data = r.json()
            if len(data) > 1:
                first = data[1][1]
        except ValueError:
            pass
    if r2.status_code == 200:
        try:
            data = r2.json()
            if len(data) > 1:
                last = data[1][1]
        except ValueError:
            pass

    # Count via another call
    count = 0
    try:
        rc = await client.get(
            url, params={"url": host, "output": "json", "filter": "statuscode:200", "fl": "timestamp"}, timeout=15
        )
        if rc.status_code == 200:
            data = rc.json()
            count = max(0, len(data) - 1)
    except (httpx.HTTPError, ValueError):
        pass

    return first, last, count


def _detect_techs(headers: dict[str, str], body: str) -> list[str]:
    found: set[str] = set()
    low_headers = {k.lower(): v.lower() for k, v in headers.items()}
    for tech, (hkey, pattern) in _TECH_HEADER_SIGNS.items():
        val = low_headers.get(hkey)
        if val and re.search(pattern, val, re.I):
            found.add(tech)
    for tech, rx in _TECH_BODY_SIGNS.items():
        if rx.search(body):
            found.add(tech)
    return sorted(found)


async def check_web_intel(host: str, *, timeout: float = 10.0) -> WebIntelReport:
    report = WebIntelReport(host=host)

    loop = asyncio.get_running_loop()
    try:
        report.ssl = await asyncio.wait_for(
            loop.run_in_executor(None, _fetch_ssl, host, timeout), timeout=timeout + 2
        )
    except TimeoutError:
        report.ssl = None

    async with httpx.AsyncClient(
        timeout=timeout, headers={"User-Agent": _USER_AGENT}, follow_redirects=True
    ) as client:
        for scheme in ("https", "http"):
            try:
                r = await client.get(f"{scheme}://{host}")
                report.status_code = r.status_code
                report.final_url = str(r.url)
                lower_headers = {k.lower(): v for k, v in r.headers.items()}
                report.server = lower_headers.get("server", "")
                for h in _SECURITY_HEADERS:
                    if h in lower_headers:
                        report.security_headers[h] = lower_headers[h][:200]
                report.missing_security_headers = [
                    h for h in _SECURITY_HEADERS if h not in lower_headers
                ]
                report.technologies = _detect_techs(dict(r.headers), r.text[:200_000])
                break
            except httpx.HTTPError as exc:
                report.errors.append(f"{scheme}: {type(exc).__name__}")

        first, last, count = await _wayback(client, host)
        report.wayback_first = first
        report.wayback_last = last
        report.wayback_count = count

    return report
