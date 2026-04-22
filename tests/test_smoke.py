"""Smoke tests that don't hit the network."""

from __future__ import annotations

import pytest

from osint_bot.services.email_check import _DISPOSABLE_DOMAINS, _EMAIL_RE
from osint_bot.services.ip_domain import is_ip
from osint_bot.services.phone_check import check_phone
from osint_bot.services.username_check import load_sites
from osint_bot.utils.formatting import chunk_message, kv
from osint_bot.utils.rate_limit import RateLimiter


def test_sites_loaded() -> None:
    sites = load_sites()
    assert len(sites) > 100
    for name, spec in list(sites.items())[:5]:
        assert "url" in spec, f"{name} missing url"


def test_email_regex() -> None:
    assert _EMAIL_RE.match("a@b.co")
    assert not _EMAIL_RE.match("no-at-sign")
    assert "mailinator.com" in _DISPOSABLE_DOMAINS


def test_is_ip() -> None:
    assert is_ip("8.8.8.8")
    assert is_ip("2001:4860:4860::8888")
    assert not is_ip("example.com")


async def test_phone_invalid() -> None:
    report = await check_phone("not-a-number")
    assert not report.valid


async def test_phone_valid_us() -> None:
    report = await check_phone("+14155552671")
    assert report.valid
    assert report.country_code == 1
    assert report.region == "US"


def test_chunk_message() -> None:
    text = "\n".join(f"line {i}" for i in range(2000))
    chunks = chunk_message(text, limit=1000)
    assert all(len(c) <= 1000 for c in chunks)
    assert "\n".join(chunks) == text


def test_kv_skips_empty() -> None:
    out = kv("t", [("a", "1"), ("b", ""), ("c", None)])
    assert "a:" in out
    assert "b:" not in out
    assert "c:" not in out


@pytest.mark.asyncio
async def test_rate_limiter() -> None:
    rl = RateLimiter(max_requests=2, window_seconds=60)
    ok1, _ = await rl.check(1)
    ok2, _ = await rl.check(1)
    ok3, retry = await rl.check(1)
    assert ok1 and ok2
    assert not ok3
    assert retry > 0
