from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

import httpx

from backend.app.config import DEFAULT_TICKERS, REST_TIMEOUT_SECONDS, STABLE_OR_FIAT_BASE_ASSETS
from backend.app.domain import TickerConfig
from backend.app.market_data import MarketCapInfo, MarketDataProvider, normalize_market_symbol
from backend.app.utils import log_json, parse_number

BINANCE_EXCHANGE_INFO_URL = "https://fapi.binance.com/fapi/v1/exchangeInfo"
BINANCE_24H_TICKER_URL = "https://fapi.binance.com/fapi/v1/ticker/24hr"
OKX_INSTRUMENTS_URL = "https://www.okx.com/api/v5/public/instruments?instType=SWAP"
BYBIT_INSTRUMENTS_URL = "https://api.bybit.com/v5/market/instruments-info?category=linear&limit=1000"
BITGET_CONTRACTS_URL = "https://api.bitget.com/api/v2/mix/market/contracts?productType=usdt-futures"
GATE_CONTRACTS_URL = "https://api.gateio.ws/api/v4/futures/usdt/contracts"


@dataclass(frozen=True)
class TickerUniverse:
    tickers: list[TickerConfig]
    supported_by_exchange: dict[str, set[str]]


def is_valid_base_asset(base_asset: str | None) -> bool:
    if not base_asset:
        return False
    normalized = base_asset.upper()
    return normalized.isascii() and normalized not in STABLE_OR_FIAT_BASE_ASSETS


def extract_base_asset(symbol: str) -> str | None:
    normalized = symbol.upper()
    if not normalized.endswith("USDT"):
        return None
    base_asset = normalized.removesuffix("USDT")
    if not base_asset or "_" in base_asset or "-" in base_asset:
        return None
    return base_asset if is_valid_base_asset(base_asset) else None


def extract_okx_base_asset(inst_id: str) -> str | None:
    normalized = inst_id.upper()
    if not normalized.endswith("-USDT-SWAP"):
        return None
    base_asset = normalized.removesuffix("-USDT-SWAP")
    return base_asset if is_valid_base_asset(base_asset) else None


def extract_gate_base_asset(contract: str) -> str | None:
    normalized = contract.upper()
    if not normalized.endswith("_USDT"):
        return None
    base_asset = normalized.removesuffix("_USDT")
    return base_asset if is_valid_base_asset(base_asset) else None


def extract_quote_volume_rank(records: list[dict[str, Any]]) -> dict[str, float]:
    rank: dict[str, float] = {}
    for record in records:
        base_asset = extract_base_asset(str(record.get("symbol", "")))
        quote_volume = parse_number(record.get("quoteVolume"))
        last_price = parse_number(record.get("lastPrice"))
        if not base_asset or quote_volume is None or quote_volume <= 0 or last_price is None or last_price <= 0:
            continue
        rank[base_asset] = max(rank.get(base_asset, 0), quote_volume)
    return rank


def extract_all_binance_tickers(exchange_info: dict[str, Any]) -> set[str]:
    tickers: set[str] = set()
    for record in exchange_info.get("symbols", []):
        if record.get("quoteAsset") != "USDT":
            continue
        if record.get("contractType") != "PERPETUAL" or record.get("status") != "TRADING":
            continue
        if record.get("underlyingType") != "COIN":
            continue
        base_asset = str(record.get("baseAsset", "")).upper()
        if is_valid_base_asset(base_asset):
            tickers.add(base_asset)
    return tickers


def extract_all_okx_tickers(response: dict[str, Any]) -> set[str]:
    tickers: set[str] = set()
    for record in response.get("data", []):
        if record.get("state") != "live" or record.get("ctType") != "linear":
            continue
        if record.get("settleCcy") != "USDT" or record.get("instCategory") != "1":
            continue
        base_asset = extract_okx_base_asset(str(record.get("instId", "")))
        if base_asset:
            tickers.add(base_asset)
    return tickers


def extract_all_bybit_tickers(records: list[dict[str, Any]]) -> set[str]:
    tickers: set[str] = set()
    for record in records:
        if record.get("quoteCoin") != "USDT" or record.get("status") != "Trading":
            continue
        if record.get("contractType") != "LinearPerpetual":
            continue
        if record.get("symbolType") not in {"", None}:
            continue
        base_asset = str(record.get("baseCoin", "")).upper()
        if is_valid_base_asset(base_asset):
            tickers.add(base_asset)
    return tickers


def extract_all_bitget_tickers(response: dict[str, Any]) -> set[str]:
    tickers: set[str] = set()
    for record in response.get("data", []):
        if record.get("quoteCoin") != "USDT" or record.get("symbolStatus") != "normal":
            continue
        if record.get("symbolType") != "perpetual" or record.get("isRwa") == "YES":
            continue
        base_asset = str(record.get("baseCoin", "")).upper()
        if is_valid_base_asset(base_asset):
            tickers.add(base_asset)
    return tickers


def extract_all_gate_tickers(records: list[dict[str, Any]]) -> set[str]:
    tickers: set[str] = set()
    for record in records:
        if record.get("status") != "trading" or record.get("in_delisting"):
            continue
        if record.get("contract_type"):
            continue
        base_asset = extract_gate_base_asset(str(record.get("name", "")))
        if base_asset:
            tickers.add(base_asset)
    return tickers


class AllTickerProvider:
    def __init__(
        self,
        http_client: httpx.AsyncClient | None = None,
        market_data_provider: MarketDataProvider | None = None,
    ) -> None:
        self._http_client = http_client
        self._market_data_provider = market_data_provider or MarketDataProvider(http_client)

    async def get_ticker_universe(self) -> TickerUniverse:
        owns_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=REST_TIMEOUT_SECONDS)

        try:
            (
                binance_info,
                binance_24h,
                okx_instruments,
                bybit_instruments,
                bitget_contracts,
                gate_contracts,
                market_caps,
            ) = await asyncio.gather(
                self._fetch_json(client, BINANCE_EXCHANGE_INFO_URL),
                self._fetch_json(client, BINANCE_24H_TICKER_URL),
                self._fetch_json(client, OKX_INSTRUMENTS_URL),
                self._fetch_all_bybit_instruments(client),
                self._fetch_json(client, BITGET_CONTRACTS_URL),
                self._fetch_json(client, GATE_CONTRACTS_URL),
                self._market_data_provider.get_market_caps(),
            )

            supported_by_exchange = {
                "binance": extract_all_binance_tickers(binance_info),
                "okx": extract_all_okx_tickers(okx_instruments),
                "bybit": extract_all_bybit_tickers(bybit_instruments),
                "bitget": extract_all_bitget_tickers(bitget_contracts),
                "gate": extract_all_gate_tickers(gate_contracts),
            }
            volume_rank = extract_quote_volume_rank(binance_24h if isinstance(binance_24h, list) else [])

            return self._build_universe(supported_by_exchange, volume_rank, market_caps)
        except Exception as error:
            log_json(logging.WARNING, "All ticker fetch failed; using fallback list", error=str(error))
            fallback = {exchange_id: set(DEFAULT_TICKERS) for exchange_id in ("binance", "okx", "bybit", "bitget", "gate")}
            return self._build_universe(fallback, {}, {})
        finally:
            if owns_client:
                await client.aclose()

    async def _fetch_json(self, client: httpx.AsyncClient, url: str) -> Any:
        response = await client.get(url)
        response.raise_for_status()
        return response.json()

    async def _fetch_all_bybit_instruments(self, client: httpx.AsyncClient) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        cursor = ""
        while True:
            url = BYBIT_INSTRUMENTS_URL if not cursor else f"{BYBIT_INSTRUMENTS_URL}&cursor={cursor}"
            payload = await self._fetch_json(client, url)
            result = payload.get("result", {})
            records.extend(result.get("list", []))
            cursor = result.get("nextPageCursor") or ""
            if not cursor:
                return records

    def _build_universe(
        self,
        supported_by_exchange: dict[str, set[str]],
        volume_rank: dict[str, float],
        market_caps: dict[str, MarketCapInfo],
    ) -> TickerUniverse:
        all_tickers = set().union(*supported_by_exchange.values())

        ordered = sorted(
            all_tickers,
            key=lambda ticker: (
                0 if normalize_market_symbol(ticker) in market_caps else 1,
                -market_caps.get(normalize_market_symbol(ticker), MarketCapInfo(0, None)).market_cap,
                market_caps.get(normalize_market_symbol(ticker), MarketCapInfo(0, None)).market_cap_rank or 999_999,
                0 if ticker in volume_rank else 1,
                -volume_rank.get(ticker, 0),
                ticker,
            ),
        )

        return TickerUniverse(
            tickers=[
                TickerConfig(
                    base_asset=ticker,
                    label=ticker,
                    market_cap=market_caps[normalize_market_symbol(ticker)].market_cap
                    if normalize_market_symbol(ticker) in market_caps
                    else None,
                    market_cap_rank=market_caps[normalize_market_symbol(ticker)].market_cap_rank
                    if normalize_market_symbol(ticker) in market_caps
                    else None,
                )
                for ticker in ordered
            ],
            supported_by_exchange=supported_by_exchange,
        )
