from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from backend.app.config import (
    EXCHANGES,
    EXCHANGE_WEBSOCKET_TICKER_LIMIT,
    FALLBACK_INTERVAL_SECONDS,
    STALE_AFTER_MS,
    TICKER_REFRESH_INTERVAL_SECONDS,
)
from backend.app.domain import ExchangeStatus, FundingRateSnapshot, TickerConfig
from backend.app.exchanges import BinanceAdapter, BitgetAdapter, BybitAdapter, GateAdapter, OkxAdapter
from backend.app.exchanges.base import ExchangeAdapter
from backend.app.symbols import to_exchange_symbol
from backend.app.ticker_provider import AllTickerProvider
from backend.app.utils import log_json, now_ms


def cell_key(exchange_id: str, ticker: str) -> str:
    return f"{exchange_id}:{ticker}"


class FundingHub:
    def __init__(
        self,
        ticker_provider: AllTickerProvider | None = None,
        adapters: list[ExchangeAdapter] | None = None,
    ) -> None:
        self._ticker_provider = ticker_provider or AllTickerProvider()
        self._adapters = adapters or [
            BinanceAdapter(),
            OkxAdapter(),
            BybitAdapter(),
            BitgetAdapter(),
            GateAdapter(),
        ]
        self._tickers: list[TickerConfig] = []
        self._supported_by_exchange: dict[str, set[str]] = {}
        self._cells: dict[str, FundingRateSnapshot] = {}
        self._statuses: dict[str, ExchangeStatus] = {}
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._running = False
        self._stream_stop_event: asyncio.Event | None = None
        self._tasks: list[asyncio.Task[None]] = []

    async def start(self) -> None:
        if self._running:
            return

        self._running = True
        universe = await self._ticker_provider.get_ticker_universe()
        self._tickers = universe.tickers
        self._supported_by_exchange = universe.supported_by_exchange
        await self._seed_state()
        await self._restart_exchange_streams()

        self._tasks.append(asyncio.create_task(self._fallback_loop()))
        self._tasks.append(asyncio.create_task(self._stale_loop()))
        self._tasks.append(asyncio.create_task(self._ticker_refresh_loop()))

        log_json(
            logging.INFO,
            "Python funding backend started",
            exchanges=[adapter.exchange_id for adapter in self._adapters],
            tickers=[ticker.base_asset for ticker in self._tickers],
            tickerCount=len(self._tickers),
        )
        self._tasks.append(asyncio.create_task(self.refresh_fallback_snapshots(force=True), name="fallback:initial"))

    async def stop(self) -> None:
        self._running = False
        if self._stream_stop_event:
            self._stream_stop_event.set()

        for task in self._tasks:
            task.cancel()

        for task in self._tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task

        self._tasks.clear()

    async def get_state(self) -> dict[str, Any]:
        async with self._lock:
            return self._build_state_unlocked()

    async def connect_browser(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._clients.add(websocket)
        await websocket.send_json({"type": "snapshot", "payload": await self.get_state()})

        try:
            while True:
                message = await websocket.receive_json()
                if isinstance(message, dict) and message.get("type") == "refresh":
                    await self.refresh_fallback_snapshots(force=True)
        except WebSocketDisconnect:
            return
        except Exception as error:
            log_json(logging.WARNING, "Browser websocket failed", error=str(error))
        finally:
            self._clients.discard(websocket)

    async def refresh_fallback_snapshots(self, force: bool) -> None:
        tickers_by_exchange: dict[str, list[str]] = {}
        async with self._lock:
            active_tickers = [ticker.base_asset for ticker in self._tickers if ticker.enabled]
            for adapter in self._adapters:
                supported_tickers = self._supported_by_exchange.get(adapter.exchange_id, set())
                exchange_tickers = [ticker for ticker in active_tickers if ticker in supported_tickers]
                if force:
                    tickers_by_exchange[adapter.exchange_id] = exchange_tickers
                    continue

                needed: list[str] = []
                for ticker in exchange_tickers:
                    cell = self._cells.get(cell_key(adapter.exchange_id, ticker))
                    if not cell or cell.status != "live" or self._is_stale(cell):
                        needed.append(ticker)
                tickers_by_exchange[adapter.exchange_id] = needed

        for adapter in self._adapters:
            tickers = tickers_by_exchange[adapter.exchange_id]
            if not tickers:
                continue
            try:
                snapshots = await adapter.fetch_snapshots(tickers)
                for snapshot in snapshots:
                    await self.update_snapshot(snapshot)
            except Exception as error:
                log_json(logging.ERROR, "Fallback funding refresh failed", exchangeId=adapter.exchange_id, error=str(error))

    async def update_snapshot(self, snapshot: FundingRateSnapshot) -> None:
        key = cell_key(snapshot.exchange_id, snapshot.ticker)
        async with self._lock:
            existing = self._cells.get(key)
            if existing and snapshot.status == "error" and existing.rate is not None and not self._is_stale(existing):
                return
            if (
                existing
                and snapshot.source == "rest"
                and existing.source == "websocket"
                and existing.rate is not None
                and not self._is_stale(existing)
            ):
                return

            self._cells[key] = snapshot
            payload = snapshot.to_wire()

        await self._broadcast({"type": "update", "payload": payload})

    async def update_status(self, status: ExchangeStatus) -> None:
        async with self._lock:
            self._statuses[status.exchange_id] = status
            payload = status.to_wire()

        await self._broadcast({"type": "status", "payload": payload})

    async def _seed_state(self) -> None:
        async with self._lock:
            self._statuses = {
                exchange.id: ExchangeStatus(exchange.id, "idle", now_ms())
                for exchange in EXCHANGES
            }
            self._cells = {}
            for exchange in EXCHANGES:
                for ticker in self._tickers:
                    status = "loading" if ticker.base_asset in self._supported_by_exchange.get(exchange.id, set()) else "unsupported"
                    self._cells[cell_key(exchange.id, ticker.base_asset)] = FundingRateSnapshot(
                        exchange_id=exchange.id,
                        ticker=ticker.base_asset,
                        exchange_symbol=to_exchange_symbol(exchange.id, ticker.base_asset),
                        rate=None,
                        next_funding_time=None,
                        received_at=now_ms(),
                        source="rest",
                        status=status,
                    )

    async def _restart_exchange_streams(self) -> None:
        if self._stream_stop_event:
            self._stream_stop_event.set()

        self._stream_stop_event = asyncio.Event()
        active_tickers = [ticker.base_asset for ticker in self._tickers if ticker.enabled]

        self._tasks = [
            task
            for task in self._tasks
            if not task.get_name().startswith("exchange:")
        ]
        for adapter in self._adapters:
            supported_tickers = [
                ticker for ticker in active_tickers if ticker in self._supported_by_exchange.get(adapter.exchange_id, set())
            ]
            if len(supported_tickers) > EXCHANGE_WEBSOCKET_TICKER_LIMIT:
                await self.update_status(
                    ExchangeStatus(
                        adapter.exchange_id,
                        "connected",
                        now_ms(),
                        f"Bulk REST mode for {len(supported_tickers)} tickers",
                    )
                )
                continue
            if not supported_tickers:
                await self.update_status(ExchangeStatus(adapter.exchange_id, "disconnected", now_ms(), "No supported tickers"))
                continue
            task = asyncio.create_task(
                adapter.run(supported_tickers, self.update_snapshot, self.update_status, self._stream_stop_event),
                name=f"exchange:{adapter.exchange_id}",
            )
            self._tasks.append(task)

    async def _fallback_loop(self) -> None:
        while self._running:
            await asyncio.sleep(FALLBACK_INTERVAL_SECONDS)
            await self.refresh_fallback_snapshots(force=False)

    async def _stale_loop(self) -> None:
        while self._running:
            await asyncio.sleep(5)
            stale_updates: list[dict[str, Any]] = []
            async with self._lock:
                for key, cell in list(self._cells.items()):
                    if cell.rate is None or cell.status != "live" or not self._is_stale(cell):
                        continue
                    stale_cell = FundingRateSnapshot(**{**cell.__dict__, "status": "stale"})
                    self._cells[key] = stale_cell
                    stale_updates.append(stale_cell.to_wire())

            for payload in stale_updates:
                await self._broadcast({"type": "update", "payload": payload})

    async def _ticker_refresh_loop(self) -> None:
        while self._running:
            await asyncio.sleep(TICKER_REFRESH_INTERVAL_SECONDS)
            universe = await self._ticker_provider.get_ticker_universe()
            next_tickers = universe.tickers
            current = [ticker.base_asset for ticker in self._tickers]
            incoming = [ticker.base_asset for ticker in next_tickers]
            if incoming == current and universe.supported_by_exchange == self._supported_by_exchange:
                continue

            self._tickers = next_tickers
            self._supported_by_exchange = universe.supported_by_exchange
            await self._seed_state()
            await self._restart_exchange_streams()
            await self._broadcast({"type": "snapshot", "payload": await self.get_state()})
            await self.refresh_fallback_snapshots(force=True)

    def _build_state_unlocked(self) -> dict[str, Any]:
        return {
            "updatedAt": now_ms(),
            "exchanges": [
                {"id": exchange.id, "name": exchange.name, "shortName": exchange.short_name}
                for exchange in EXCHANGES
            ],
            "tickers": [ticker.to_wire() for ticker in self._tickers],
            "cells": [cell.to_wire() for cell in self._cells.values()],
            "statuses": [status.to_wire() for status in self._statuses.values()],
        }

    def _is_stale(self, cell: FundingRateSnapshot) -> bool:
        return now_ms() - cell.received_at > STALE_AFTER_MS

    async def _broadcast(self, message: dict[str, Any]) -> None:
        disconnected: list[WebSocket] = []
        for client in self._clients:
            try:
                await client.send_json(message)
            except Exception:
                disconnected.append(client)

        for client in disconnected:
            self._clients.discard(client)
