from __future__ import annotations

import json

import httpx

from backend.app.exchanges.base import ExchangeAdapter, create_error_snapshot, create_snapshot, json_loads
from backend.app.symbols import build_symbol_to_ticker, to_exchange_symbol


class BitgetAdapter(ExchangeAdapter):
    exchange_id = "bitget"

    def websocket_url(self, tickers: list[str]) -> str:
        return "wss://ws.bitget.com/v2/ws/public"

    async def subscribe(self, websocket, tickers: list[str]) -> None:
        await websocket.send(json.dumps(
            {
                "op": "subscribe",
                "args": [
                    {
                        "instType": "USDT-FUTURES",
                        "channel": "ticker",
                        "instId": to_exchange_symbol(self.exchange_id, ticker),
                    }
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
        exchange_symbol = message.get("arg", {}).get("instId")
        records = message.get("data")
        if not exchange_symbol or not isinstance(records, list):
            return []

        ticker = build_symbol_to_ticker(self.exchange_id, tickers).get(exchange_symbol)
        if not ticker:
            return []

        snapshots = []
        for record in records:
            if record.get("fundingRate") is None:
                continue
            snapshots.append(
                create_snapshot(
                    exchange_id=self.exchange_id,
                    ticker=ticker,
                    exchange_symbol=exchange_symbol,
                    rate=record.get("fundingRate"),
                    next_funding_time=record.get("nextUpdateTime") or record.get("nextUpdate") or record.get("fundingTime"),
                    received_at=message.get("ts") or record.get("ts"),
                    source="websocket",
                )
            )
        return snapshots

    async def fetch_snapshot(self, client: httpx.AsyncClient, ticker: str):
        symbol = to_exchange_symbol(self.exchange_id, ticker)
        url = f"https://api.bitget.com/api/v2/mix/market/current-fund-rate?symbol={symbol}&productType=usdt-futures"
        try:
            http_response = await client.get(url)
            http_response.raise_for_status()
            response = http_response.json()
            data = response.get("data")
            record = data[0] if isinstance(data, list) and data else data
            if response.get("code") != "00000" or not record:
                return create_error_snapshot(self.exchange_id, ticker, response.get("msg") or "Bitget empty response")
            return create_snapshot(
                exchange_id=self.exchange_id,
                ticker=ticker,
                exchange_symbol=symbol,
                rate=record.get("fundingRate"),
                next_funding_time=record.get("nextUpdateTime") or record.get("nextUpdate") or record.get("fundingTime"),
                received_at=record.get("ts"),
                source="rest",
            )
        except Exception as error:
            return create_error_snapshot(self.exchange_id, ticker, f"Bitget REST fetch failed: {error}")

    async def fetch_snapshots(self, tickers: list[str]):
        requested = set(tickers)
        symbol_to_ticker = build_symbol_to_ticker(self.exchange_id, tickers)
        snapshots = []
        seen: set[str] = set()

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://api.bitget.com/api/v2/mix/market/current-fund-rate?productType=usdt-futures"
                )
                response.raise_for_status()
                payload = response.json()

            if payload.get("code") != "00000":
                raise ValueError(payload.get("msg") or "Bitget bulk response failed")

            for record in payload.get("data", []):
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
                        next_funding_time=record.get("nextUpdateTime") or record.get("nextUpdate") or record.get("fundingTime"),
                        received_at=payload.get("requestTime") or record.get("ts"),
                        source="rest",
                    )
                )
        except Exception as error:
            return [create_error_snapshot(self.exchange_id, ticker, f"Bitget bulk REST fetch failed: {error}") for ticker in tickers]

        snapshots.extend(
            create_error_snapshot(self.exchange_id, ticker, "Bitget funding record not found")
            for ticker in sorted(requested - seen)
        )
        return snapshots
