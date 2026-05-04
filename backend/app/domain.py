from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

FundingSource = Literal["websocket", "rest"]
FundingCellStatus = Literal["loading", "live", "stale", "error", "unsupported"]
ExchangeConnectionState = Literal[
    "idle",
    "connecting",
    "connected",
    "reconnecting",
    "disconnected",
    "error",
]


@dataclass(frozen=True)
class TickerConfig:
    base_asset: str
    label: str
    enabled: bool = True
    market_cap: float | None = None
    market_cap_rank: int | None = None

    def to_wire(self) -> dict[str, object]:
        return {
            "baseAsset": self.base_asset,
            "label": self.label,
            "enabled": self.enabled,
            "marketCap": self.market_cap,
            "marketCapRank": self.market_cap_rank,
        }


@dataclass(frozen=True)
class FundingRateSnapshot:
    exchange_id: str
    ticker: str
    exchange_symbol: str
    rate: float | None
    next_funding_time: int | None
    received_at: int
    source: FundingSource
    status: FundingCellStatus
    error: str | None = None

    def to_wire(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "exchangeId": self.exchange_id,
            "ticker": self.ticker,
            "exchangeSymbol": self.exchange_symbol,
            "rate": self.rate,
            "nextFundingTime": self.next_funding_time,
            "receivedAt": self.received_at,
            "source": self.source,
            "status": self.status,
        }
        if self.error:
            payload["error"] = self.error
        return payload


@dataclass(frozen=True)
class ExchangeStatus:
    exchange_id: str
    state: ExchangeConnectionState
    updated_at: int
    message: str | None = None

    def to_wire(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "exchangeId": self.exchange_id,
            "state": self.state,
            "updatedAt": self.updated_at,
        }
        if self.message:
            payload["message"] = self.message
        return payload
