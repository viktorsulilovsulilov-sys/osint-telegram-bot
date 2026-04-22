"""Bitcoin address lookup via the free blockstream.info API."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import httpx

_BTC_ADDR_RE = re.compile(r"^(bc1[a-z0-9]{39,59}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})$")


@dataclass(slots=True)
class BitcoinReport:
    address: str
    valid_format: bool
    tx_count: int = 0
    total_received_sats: int = 0
    total_sent_sats: int = 0
    balance_sats: int = 0
    unconfirmed_sats: int = 0
    first_seen_height: int | None = None
    last_tx_hashes: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def balance_btc(self) -> float:
        return self.balance_sats / 1e8

    @property
    def total_received_btc(self) -> float:
        return self.total_received_sats / 1e8


async def check_bitcoin(address: str, *, timeout: float = 15.0) -> BitcoinReport:
    address = address.strip()
    report = BitcoinReport(address=address, valid_format=bool(_BTC_ADDR_RE.match(address)))
    if not report.valid_format:
        report.errors.append("invalid BTC address format")
        return report

    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            stats_r = await client.get(f"https://blockstream.info/api/address/{address}")
            txs_r = await client.get(f"https://blockstream.info/api/address/{address}/txs")
        except httpx.HTTPError as exc:
            report.errors.append(f"blockstream: {type(exc).__name__}")
            return report

    if stats_r.status_code != 200:
        report.errors.append(f"blockstream HTTP {stats_r.status_code}")
        return report
    try:
        stats = stats_r.json()
    except ValueError:
        report.errors.append("bad json")
        return report

    chain = stats.get("chain_stats", {})
    mempool = stats.get("mempool_stats", {})
    funded = int(chain.get("funded_txo_sum", 0))
    spent = int(chain.get("spent_txo_sum", 0))
    report.total_received_sats = funded
    report.total_sent_sats = spent
    report.balance_sats = funded - spent
    report.unconfirmed_sats = int(mempool.get("funded_txo_sum", 0)) - int(
        mempool.get("spent_txo_sum", 0)
    )
    report.tx_count = int(chain.get("tx_count", 0)) + int(mempool.get("tx_count", 0))

    if txs_r.status_code == 200:
        try:
            txs = txs_r.json()
        except ValueError:
            txs = []
        report.last_tx_hashes = [t.get("txid", "") for t in txs[:5] if isinstance(t, dict)]
        # Smallest block height across funding txs
        heights = [
            t.get("status", {}).get("block_height")
            for t in txs
            if isinstance(t, dict) and t.get("status", {}).get("confirmed")
        ]
        heights = [h for h in heights if isinstance(h, int)]
        if heights:
            report.first_seen_height = min(heights)

    return report
