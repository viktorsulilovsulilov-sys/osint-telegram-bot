"""Smoke tests that don't hit the network."""

from __future__ import annotations

import pytest

from osint_bot.services.crypto_check import _BTC_ADDR_RE, check_bitcoin
from osint_bot.services.email_check import _DISPOSABLE_DOMAINS, _EMAIL_RE
from osint_bot.services.ip_domain import is_ip
from osint_bot.services.phone_check import check_phone
from osint_bot.services.username_check import load_sites
from osint_bot.utils.formatting import chunk_message, kv
from osint_bot.utils.rate_limit import RateLimiter
from osint_bot.utils.variants import variations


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


def test_btc_address_regex() -> None:
    assert _BTC_ADDR_RE.match("bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq")
    assert _BTC_ADDR_RE.match("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")
    assert _BTC_ADDR_RE.match("3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy")
    assert not _BTC_ADDR_RE.match("notabtcaddress")


async def test_bitcoin_invalid() -> None:
    r = await check_bitcoin("not-an-address")
    assert not r.valid_format
    assert r.errors


def test_variations() -> None:
    out = variations("john", limit=20)
    assert "john" in out
    assert "john1" in out
    assert "the_john" in out
    assert len(out) <= 20
    # Ensure no duplicates
    assert len(out) == len(set(out))


def test_variations_respects_limit() -> None:
    out = variations("x" * 60, limit=5)
    assert len(out) <= 5
