"""Public Telegram profile lookup via t.me/<username> OG-tag scraping."""

from __future__ import annotations

import re
from dataclasses import dataclass

import httpx

_OG_RE = re.compile(r'<meta\s+property="(og:[^"]+)"\s+content="([^"]*)"', re.IGNORECASE)
_TGME_PAGE_RE = re.compile(r'<div\s+class="tgme_page_extra">([^<]+)</div>', re.IGNORECASE)


@dataclass(slots=True)
class TelegramProfileReport:
    username: str
    exists: bool
    type: str = ""  # user | bot | channel | group | unknown
    title: str = ""
    description: str = ""
    image: str = ""
    extra: str = ""  # subscribers / online members etc.
    url: str = ""
    errors: list[str] = ""  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if not isinstance(self.errors, list):
            self.errors = []


async def check_telegram(username: str, *, timeout: float = 10.0) -> TelegramProfileReport:
    uname = username.lstrip("@").strip()
    url = f"https://t.me/{uname}"
    report = TelegramProfileReport(username=uname, exists=False, url=url)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        try:
            r = await client.get(url)
        except httpx.HTTPError as exc:
            report.errors.append(type(exc).__name__)
            return report

    if r.status_code != 200:
        report.errors.append(f"HTTP {r.status_code}")
        return report

    html = r.text
    og = dict(_OG_RE.findall(html))
    title = og.get("og:title", "")
    desc = og.get("og:description", "")
    image = og.get("og:image", "")

    if not title and "tgme_page_title" not in html:
        return report

    report.exists = True
    report.title = title
    report.description = desc
    report.image = image

    extra_match = _TGME_PAGE_RE.search(html)
    if extra_match:
        report.extra = extra_match.group(1).strip()

    # Heuristic: identify type.
    low = (report.extra + " " + desc + " " + title).lower()
    if "bot" in uname.lower().split("_")[-1] or "bot" in title.lower():
        report.type = "bot"
    elif "subscriber" in low or "подписчик" in low or "members" in low:
        report.type = "channel"
    elif "online" in low or "group" in low or "группа" in low:
        report.type = "group"
    else:
        report.type = "user"

    return report
