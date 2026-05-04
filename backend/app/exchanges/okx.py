from __future__ import annotations

import json

import httpx

from backend.app.exchanges.base import ExchangeAdapter, create_error_snapshot, create_snapshot, json_loads
from backend.app.symbols import build_symbol_to_ticker, to_exchange_symbol


class OkxAdapter(ExchangeAdapter):
    exchange_id = "okx"

    def websocket_url(self, tickers: list[str]) -> str:
        return "wss://ws.okx.com:8443/ws/v5/public"

    async def subscribe(self, websocket, tickers: list[str]) -> None:
        await websocket.send(json.dumps(
            {
                "op": "subscribe",
                "args": [
                    {"channel": "funding-rate", "instId": to_exchange_symbol(self.exchange_id, ticker)}
                    for ticker in tickers
                ],
            }
        ))

    async def send_heartbeat(self, websocket) -> None:
        await websocket.send("ping")

    def normalize_message(self, raw: str | bytes, tickers: list[str]):
        if raw == "pong" or raw == b"pong":
            return []

        message = json_loads(raw)
        records = message.get("data")
        if not isinstance(records, list):
            return []

        symbol_to_ticker = build_symbol_to_ticker(self.exchange_id, tickers)
        snapshots = []
        for record in records:
            exchange_symbol = record.get("instId")
            ticker = symbol_to_ticker.get(exchange_symbol)
            if not ticker or record.get("fundingRate") is None:
                continue
            snapshots.append(
                create_snapshot(
                    exchange_id=self.exchange_id,
                    ticker=ticker,
                    exchange_symbol=exchange_symbol,
                    rate=record.get("fundingRate"),
                    next_funding_time=record.get("nextFundingTime") or record.get("fundingTime"),
                    received_at=record.get("ts"),
                    source="websocket",
                )
            )
        return snapshots

    async def fetch_snapshot(self, client: httpx.AsyncClient, ticker: str):
        symbol = to_exchange_symbol(self.exchange_id, ticker)
        url = f"https://www.okx.com/api/v5/public/funding-rate?instId={symbol}"
        try:
            http_response = await client.get(url)
            http_response.raise_for_status()
            response = http_response.json()
            record = response.get("data", [None])[0]
            if response.get("code") != "0" or not record:
                return create_error_snapshot(self.exchange_id, ticker, response.get("msg") or "OKX empty response")
            return create_snapshot(
                exchange_id=self.exchange_id,
                ticker=ticker,
                exchange_symbol=record.get("instId", symbol),
                rate=record.get("fundingRate"),
                next_funding_time=record.get("nextFundingTime") or record.get("fundingTime"),
                received_at=record.get("ts"),
                source="rest",
            )
        except Exception as error:
            return create_error_snapshot(self.exchange_id, ticker, f"OKX REST fetch failed: {error}")
