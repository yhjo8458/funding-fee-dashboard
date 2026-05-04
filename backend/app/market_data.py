from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from backend.app.config import REST_TIMEOUT_SECONDS
from backend.app.utils import log_json, parse_number

COINGECKO_MARKETS_URL = "https://api.coingecko.com/api/v3/coins/markets"
COINGECKO_PAGE_SIZE = 250
COINGECKO_MAX_PAGES = 3


@dataclass(frozen=True)
class MarketCapInfo:
    market_cap: float
    market_cap_rank: int | None


def normalize_market_symbol(ticker: str) -> str:
    normalized = ticker.upper()
    for prefix in ("1000000", "100000", "10000", "1000"):
        if normalized.startswith(prefix) and len(normalized) > len(prefix):
            return normalized.removeprefix(prefix)
    return normalized


def build_market_cap_lookup(pages: list[list[dict[str, Any]]]) -> dict[str, MarketCapInfo]:
    lookup: dict[str, MarketCapInfo] = {}

    for page in pages:
        for record in page:
            symbol = str(record.get("symbol", "")).upper()
            market_cap = parse_number(record.get("market_cap"))
            if not symbol or market_cap is None or market_cap <= 0 or symbol in lookup:
                continue

            rank = record.get("market_cap_rank")
            lookup[symbol] = MarketCapInfo(
                market_cap=market_cap,
                market_cap_rank=int(rank) if isinstance(rank, int) else None,
            )

    return lookup


class MarketDataProvider:
    def __init__(self, http_client: httpx.AsyncClient | None = None) -> None:
        self._http_client = http_client

    async def get_market_caps(self) -> dict[str, MarketCapInfo]:
        owns_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=REST_TIMEOUT_SECONDS)

        try:
            pages: list[list[dict[str, Any]]] = []
            for page in range(1, COINGECKO_MAX_PAGES + 1):
                response = await client.get(
                    COINGECKO_MARKETS_URL,
                    params={
                        "vs_currency": "usd",
                        "order": "market_cap_desc",
                        "per_page": COINGECKO_PAGE_SIZE,
                        "page": page,
                        "sparkline": "false",
                    },
                    headers={"accept": "application/json"},
                )
                if response.status_code == 429 and pages:
                    log_json(logging.WARNING, "CoinGecko rate limit reached; using partial market cap pages")
                    break
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, list) or not payload:
                    break
                pages.append(payload)

            return build_market_cap_lookup(pages)
        except Exception as error:
            log_json(logging.WARNING, "Market cap fetch failed; sorting unknown market caps last", error=str(error))
            return {}
        finally:
            if owns_client:
                await client.aclose()
