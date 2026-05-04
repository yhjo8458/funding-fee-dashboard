from __future__ import annotations

import json
import time

import httpx

from backend.app.exchanges.base import ExchangeAdapter, create_error_snapshot, create_snapshot, json_loads
from backend.app.symbols import build_symbol_to_ticker, to_exchange_symbol


class GateAdapter(ExchangeAdapter):
    exchange_id = "gate"

    def websocket_url(self, tickers: list[str]) -> str:
        return "wss://fx-ws.gateio.ws/v4/ws/usdt"

    async def subscribe(self, websocket, tickers: list[str]) -> None:
        await websocket.send(json.dumps(
            {
                "time": int(time.time()),
                "channel": "futures.tickers",
                "event": "subscribe",
                "payload": [to_exchange_symbol(self.exchange_id, ticker) for ticker in tickers],
            }
        ))

    async def send_heartbeat(self, websocket) -> None:
        await websocket.send(json.dumps({"time": int(time.time()), "channel": "futures.ping"}))

    def normalize_message(self, raw: str | bytes, tickers: list[str]):
        message = json_loads(raw)
        if message.get("channel") != "futures.tickers" or not message.get("result"):
            return []

        records = message["result"] if isinstance(message["result"], list) else [message["result"]]
        symbol_to_ticker = build_symbol_to_ticker(self.exchange_id, tickers)
        snapshots = []
        for record in records:
            exchange_symbol = record.get("contract") or record.get("name")
            ticker = symbol_to_ticker.get(exchange_symbol)
            if not ticker:
                continue
            snapshots.append(
                create_snapshot(
                    exchange_id=self.exchange_id,
                    ticker=ticker,
                    exchange_symbol=exchange_symbol,
                    rate=record.get("funding_rate") or record.get("funding_rate_indicative"),
                    next_funding_time=record.get("funding_next_apply"),
                    received_at=message.get("time_ms"),
                    source="websocket",
                )
            )
        return snapshots

    async def fetch_snapshot(self, client: httpx.AsyncClient, ticker: str):
        symbol = to_exchange_symbol(self.exchange_id, ticker)
        url = f"https://api.gateio.ws/api/v4/futures/usdt/contracts/{symbol}"
        try:
            response = await client.get(url)
            response.raise_for_status()
            record = response.json()
            return create_snapshot(
                exchange_id=self.exchange_id,
                ticker=ticker,
                exchange_symbol=symbol,
                rate=record.get("funding_rate") or record.get("funding_rate_indicative"),
                next_funding_time=record.get("funding_next_apply"),
                source="rest",
            )
        except Exception as error:
            return create_error_snapshot(self.exchange_id, ticker, f"Gate REST fetch failed: {error}")

    async def fetch_snapshots(self, tickers: list[str]):
        requested = set(tickers)
        symbol_to_ticker = build_symbol_to_ticker(self.exchange_id, tickers)
        snapshots = []
        seen: set[str] = set()

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get("https://api.gateio.ws/api/v4/futures/usdt/contracts")
                response.raise_for_status()
                records = response.json()

            for record in records:
                exchange_symbol = record.get("name")
                ticker = symbol_to_ticker.get(exchange_symbol)
                if not ticker:
                    continue
                seen.add(ticker)
                snapshots.append(
                    create_snapshot(
                        exchange_id=self.exchange_id,
                        ticker=ticker,
                        exchange_symbol=exchange_symbol,
                        rate=record.get("funding_rate") or record.get("funding_rate_indicative"),
                        next_funding_time=record.get("funding_next_apply"),
                        source="rest",
                    )
                )
        except Exception as error:
            return [create_error_snapshot(self.exchange_id, ticker, f"Gate bulk REST fetch failed: {error}") for ticker in tickers]

        snapshots.extend(
            create_error_snapshot(self.exchange_id, ticker, "Gate funding record not found")
            for ticker in sorted(requested - seen)
        )
        return snapshots
