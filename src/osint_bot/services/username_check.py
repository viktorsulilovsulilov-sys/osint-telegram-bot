"""Username availability checker (Sherlock-compatible).

Uses the `data.json` site list maintained by the Sherlock project
(https://github.com/sherlock-project/sherlock, MIT license).
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from importlib import resources
from typing import Any, Literal

import httpx

_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
}

Status = Literal["found", "not_found", "error", "skipped"]


@dataclass(slots=True)
class SiteResult:
    site: str
    url: str
    status: Status
    detail: str = ""


def load_sites() -> dict[str, dict[str, Any]]:
    raw = resources.files("osint_bot.data").joinpath("sites.json").read_text(encoding="utf-8")
    data: dict[str, Any] = json.loads(raw)
    return {k: v for k, v in data.items() if not k.startswith("$") and isinstance(v, dict)}


async def _check_one(
    client: httpx.AsyncClient,
    name: str,
    spec: dict[str, Any],
    username: str,
) -> SiteResult:
    url_template = spec.get("url")
    if not url_template:
        return SiteResult(name, "", "skipped", "no url")

    regex = spec.get("regexCheck")
    if regex and not re.match(regex, username):
        return SiteResult(name, "", "skipped", "username fails site regex")

    url = url_template.replace("{}", username)
    method = (spec.get("request_method") or "GET").upper()
    head_only = bool(spec.get("request_head_only"))
    if head_only and method == "GET":
        method = "HEAD"
    headers = dict(_DEFAULT_HEADERS)
    headers.update(spec.get("headers") or {})
    payload = spec.get("request_payload")

    probe_url = spec.get("urlProbe") or url

    try:
        resp = await client.request(
            method,
            probe_url,
            headers=headers,
            json=payload if payload is not None else None,
            follow_redirects=True,
        )
    except httpx.TimeoutException:
        return SiteResult(name, url, "error", "timeout")
    except httpx.HTTPError as exc:
        return SiteResult(name, url, "error", type(exc).__name__)

    err_type = spec.get("errorType", "status_code")
    text = resp.text if resp.content else ""

    if err_type == "message":
        err_msg = spec.get("errorMsg") or []
        if isinstance(err_msg, str):
            err_msg = [err_msg]
        if any(m in text for m in err_msg):
            return SiteResult(name, url, "not_found")
        if resp.status_code >= 400:
            return SiteResult(name, url, "not_found")
        return SiteResult(name, url, "found")

    if err_type == "response_url":
        err_url = spec.get("errorUrl") or ""
        final = str(resp.url)
        if err_url and err_url.replace("{}", username) == final:
            return SiteResult(name, url, "not_found")
        if resp.status_code >= 400:
            return SiteResult(name, url, "not_found")
        return SiteResult(name, url, "found")

    # Default: status_code
    if resp.status_code == 200:
        return SiteResult(name, url, "found")
    if resp.status_code in (404, 410):
        return SiteResult(name, url, "not_found")
    return SiteResult(name, url, "error", f"HTTP {resp.status_code}")


async def check_username(
    username: str,
    *,
    concurrency: int = 50,
    timeout: float = 10.0,
    sites: dict[str, dict[str, Any]] | None = None,
    on_progress: asyncio.Queue[SiteResult] | None = None,
) -> list[SiteResult]:
    """Check `username` against all sites concurrently."""
    sites = sites or load_sites()
    sem = asyncio.Semaphore(concurrency)

    limits = httpx.Limits(max_connections=concurrency * 2, max_keepalive_connections=concurrency)
    async with httpx.AsyncClient(timeout=timeout, limits=limits, http2=False) as client:

        async def _bounded(name: str, spec: dict[str, Any]) -> SiteResult:
            async with sem:
                res = await _check_one(client, name, spec, username)
                if on_progress is not None:
                    await on_progress.put(res)
                return res

        tasks = [asyncio.create_task(_bounded(n, s)) for n, s in sites.items()]
        return await asyncio.gather(*tasks)
