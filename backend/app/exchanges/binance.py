from __future__ import annotations

import httpx

from backend.app.exchanges.base import ExchangeAdapter, create_error_snapshot, create_snapshot, json_loads
from backend.app.symbols import build_symbol_to_ticker, to_exchange_symbol


class BinanceAdapter(ExchangeAdapter):
    exchange_id = "binance"

    def websocket_url(self, tickers: list[str]) -> str:
        streams = "/".join(f"{to_exchange_symbol(self.exchange_id, ticker).lower()}@markPrice@1s" for ticker in tickers)
        return f"wss://fstream.binance.com/stream?streams={streams}"

    def normalize_message(self, raw: str | bytes, tickers: list[str]):
        message = json_loads(raw)
        data = message.get("data", message)
        exchange_symbol = data.get("s")
        if not exchange_symbol:
            return []

        ticker = build_symbol_to_ticker(self.exchange_id, tickers).get(exchange_symbol)
        if not ticker or data.get("r") is None:
            return []

        return [
            create_snapshot(
                exchange_id=self.exchange_id,
                ticker=ticker,
                exchange_symbol=exchange_symbol,
                rate=data.get("r"),
                next_funding_time=data.get("T"),
                received_at=data.get("E"),
                source="websocket",
            )
        ]

    async def fetch_snapshot(self, client: httpx.AsyncClient, ticker: str):
        symbol = to_exchange_symbol(self.exchange_id, ticker)
        url = f"https://fapi.binance.com/fapi/v1/premiumIndex?symbol={symbol}"
        try:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()
            return create_snapshot(
                exchange_id=self.exchange_id,
                ticker=ticker,
                exchange_symbol=data.get("symbol", symbol),
                rate=data.get("lastFundingRate"),
                next_funding_time=data.get("nextFundingTime"),
                received_at=data.get("time"),
                source="rest",
            )
        except Exception as error:
            return create_error_snapshot(self.exchange_id, ticker, f"Binance REST fetch failed: {error}")

    async def fetch_snapshots(self, tickers: list[str]):
        requested = set(tickers)
        symbol_to_ticker = build_symbol_to_ticker(self.exchange_id, tickers)
        snapshots = []
        seen: set[str] = set()

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get("https://fapi.binance.com/fapi/v1/premiumIndex")
                response.raise_for_status()
                records = response.json()

            for record in records:
                exchange_symbol = record.get("symbol")
                ticker = symbol_to_ticker.get(exchange_symbol)
                if not ticker:
                    continue
                seen.add(ticker)
                snapshots.append(
                    create_snapshot(
                        exchange_id=self.exchange_id,
                        ticker=ticker,
                        exchange_symbol=exchange_symbol,
                        rate=record.get("lastFundingRate"),
                        next_funding_time=record.get("nextFundingTime"),
                        received_at=record.get("time"),
                        source="rest",
                    )
                )
        except Exception as error:
            return [create_error_snapshot(self.exchange_id, ticker, f"Binance bulk REST fetch failed: {error}") for ticker in tickers]

        snapshots.extend(
            create_error_snapshot(self.exchange_id, ticker, "Binance funding record not found")
            for ticker in sorted(requested - seen)
        )
        return snapshots
