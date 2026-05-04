from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExchangeConfig:
    id: str
    name: str
    short_name: str


EXCHANGES: tuple[ExchangeConfig, ...] = (
    ExchangeConfig(id="binance", name="Binance", short_name="Binance"),
    ExchangeConfig(id="okx", name="OKX", short_name="OKX"),
    ExchangeConfig(id="bybit", name="Bybit", short_name="Bybit"),
    ExchangeConfig(id="bitget", name="Bitget", short_name="Bitget"),
    ExchangeConfig(id="gate", name="Gate", short_name="Gate"),
)

DEFAULT_TICKERS: tuple[str, ...] = (
    "BTC",
    "ETH",
    "SOL",
    "XRP",
    "DOGE",
    "BNB",
    "BCH",
    "SUI",
    "ADA",
    "LINK",
    "AVAX",
    "TRX",
    "TON",
    "DOT",
    "LTC",
    "UNI",
    "NEAR",
    "APT",
    "ARB",
    "OP",
)

STALE_AFTER_MS = 75_000
FALLBACK_INTERVAL_SECONDS = 30
TICKER_REFRESH_INTERVAL_SECONDS = 15 * 60
REST_TIMEOUT_SECONDS = 8
REST_CONCURRENCY_LIMIT = 20
EXCHANGE_WEBSOCKET_TICKER_LIMIT = 80
RECONNECT_BASE_SECONDS = 1
RECONNECT_MAX_SECONDS = 30
HEARTBEAT_SECONDS = 20

CORS_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)

STABLE_OR_FIAT_BASE_ASSETS = {
    "USDC",
    "FDUSD",
    "TUSD",
    "BUSD",
    "USDP",
    "DAI",
    "EUR",
    "TRY",
    "XAU",
    "XAG",
    "CL",
}
