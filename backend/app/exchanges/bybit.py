from __future__ import annotations

import json

import httpx

from backend.app.exchanges.base import ExchangeAdapter, create_error_snapshot, create_snapshot, json_loads
from backend.app.symbols import build_symbol_to_ticker, to_exchange_symbol


class BybitAdapter(ExchangeAdapter):
    exchange_id = "bybit"

    def websocket_url(self, tickers: list[str]) -> str:
        return "wss://stream.bybit.com/v5/public/linear"

    async def subscribe(self, websocket, tickers: list[str]) -> None:
        await websocket.send(json.dumps(
            {
                "op": "subscribe",
                "args": [f"tickers.{to_exchange_symbol(self.exchange_id, ticker)}" for ticker in tickers],
            }
        ))

    async def send_heartbeat(self, websocket) -> None:
        await websocket.send(json.dumps({"op": "ping"}))

    def normalize_message(self, raw: str | bytes, tickers: list[str]):
        message = json_loads(raw)
        data = message.get("data")
        if not data:
            return []

        records = data if isinstance(data, list) else [data]
        symbol_to_ticker = build_symbol_to_ticker(self.exchange_id, tickers)
        snapshots = []
        for record in records:
            exchange_symbol = record.get("symbol")
            ticker = symbol_to_ticker.get(exchange_symbol)
            if not ticker or record.get("fundingRate") is None:
                continue
            snapshots.append(
                create_snapshot(
                    exchange_id=self.exchange_id,
                    ticker=ticker,
                    exchange_symbol=exchange_symbol,
                    rate=record.get("fundingRate"),
                    next_funding_time=record.get("nextFundingTime"),
                    received_at=message.get("ts"),
                    source="websocket",
                )
            )
        return snapshots

    async def fetch_snapshot(self, client: httpx.AsyncClient, ticker: str):
        symbol = to_exchange_symbol(self.exchange_id, ticker)
        url = f"https://api.bybit.com/v5/market/tickers?category=linear&symbol={symbol}"
        try:
            http_response = await client.get(url)
            http_response.raise_for_status()
            response = http_response.json()
            record = response.get("result", {}).get("list", [None])[0]
            if response.get("retCode") != 0 or not record:
                return create_error_snapshot(self.exchange_id, ticker, response.get("retMsg") or "Bybit empty response")
            return create_snapshot(
                exchange_id=self.exchange_id,
                ticker=ticker,
                exchange_symbol=record.get("symbol", symbol),
                rate=record.get("fundingRate"),
                next_funding_time=record.get("nextFundingTime"),
                received_at=response.get("time"),
                source="rest",
            )
        except Exception as error:
            return create_error_snapshot(self.exchange_id, ticker, f"Bybit REST fetch failed: {error}")

    async def fetch_snapshots(self, tickers: list[str]):
        requested = set(tickers)
        symbol_to_ticker = build_symbol_to_ticker(self.exchange_id, tickers)
        snapshots = []
        seen: set[str] = set()

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get("https://api.bybit.com/v5/market/tickers?category=linear")
                response.raise_for_status()
                payload = response.json()

            if payload.get("retCode") != 0:
                raise ValueError(payload.get("retMsg") or "Bybit bulk response failed")

            for record in payload.get("result", {}).get("list", []):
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
                        rate=record.get("fundingRate"),
                        next_funding_time=record.get("nextFundingTime"),
                        received_at=payload.get("time"),
                        source="rest",
                    )
                )
        except Exception as error:
            return [create_error_snapshot(self.exchange_id, ticker, f"Bybit bulk REST fetch failed: {error}") for ticker in tickers]

        snapshots.extend(
            create_error_snapshot(self.exchange_id, ticker, "Bybit funding record not found")
            for ticker in sorted(requested - seen)
        )
        return snapshots
