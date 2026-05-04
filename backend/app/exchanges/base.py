from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
import websockets
from websockets.exceptions import ConnectionClosed

from backend.app.config import (
    HEARTBEAT_SECONDS,
    RECONNECT_BASE_SECONDS,
    RECONNECT_MAX_SECONDS,
    REST_CONCURRENCY_LIMIT,
    REST_TIMEOUT_SECONDS,
)
from backend.app.domain import ExchangeStatus, FundingRateSnapshot
from backend.app.symbols import to_exchange_symbol
from backend.app.utils import log_json, now_ms, parse_number, parse_timestamp_ms

SnapshotCallback = Callable[[FundingRateSnapshot], Awaitable[None]]
StatusCallback = Callable[[ExchangeStatus], Awaitable[None]]


def create_snapshot(
    *,
    exchange_id: str,
    ticker: str,
    exchange_symbol: str,
    rate: Any,
    next_funding_time: Any = None,
    received_at: Any = None,
    source: str,
) -> FundingRateSnapshot:
    parsed_rate = parse_number(rate)
    return FundingRateSnapshot(
        exchange_id=exchange_id,
        ticker=ticker,
        exchange_symbol=exchange_symbol,
        rate=parsed_rate,
        next_funding_time=parse_timestamp_ms(next_funding_time),
        received_at=parse_timestamp_ms(received_at) or now_ms(),
        source=source,  # type: ignore[arg-type]
        status="live" if parsed_rate is not None else "unsupported",
    )


def create_error_snapshot(exchange_id: str, ticker: str, error: str) -> FundingRateSnapshot:
    return FundingRateSnapshot(
        exchange_id=exchange_id,
        ticker=ticker,
        exchange_symbol=to_exchange_symbol(exchange_id, ticker),
        rate=None,
        next_funding_time=None,
        received_at=now_ms(),
        source="rest",
        status="error",
        error=error,
    )


class ExchangeAdapter(ABC):
    exchange_id: str

    async def run(
        self,
        tickers: list[str],
        on_snapshot: SnapshotCallback,
        on_status: StatusCallback,
        stop_event: asyncio.Event,
    ) -> None:
        attempt = 0

        while not stop_event.is_set():
            state = "connecting" if attempt == 0 else "reconnecting"
            await on_status(ExchangeStatus(self.exchange_id, state, now_ms()))

            try:
                await self._connect_once(tickers, on_snapshot, on_status, stop_event)
                attempt = 0
            except asyncio.CancelledError:
                raise
            except Exception as error:
                attempt += 1
                log_json(logging.WARNING, "Exchange websocket failed", exchangeId=self.exchange_id, error=str(error))
                await on_status(ExchangeStatus(self.exchange_id, "error", now_ms(), str(error)))

            if stop_event.is_set():
                break

            delay = min(RECONNECT_BASE_SECONDS * (2 ** max(attempt - 1, 0)), RECONNECT_MAX_SECONDS)
            await on_status(ExchangeStatus(self.exchange_id, "reconnecting", now_ms(), f"Reconnect in {delay}s"))

            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(stop_event.wait(), timeout=delay)

        await on_status(ExchangeStatus(self.exchange_id, "disconnected", now_ms()))

    async def _connect_once(
        self,
        tickers: list[str],
        on_snapshot: SnapshotCallback,
        on_status: StatusCallback,
        stop_event: asyncio.Event,
    ) -> None:
        async with websockets.connect(self.websocket_url(tickers), ping_interval=None) as websocket:
            await on_status(ExchangeStatus(self.exchange_id, "connected", now_ms()))
            await self.subscribe(websocket, tickers)

            heartbeat_task = asyncio.create_task(self._heartbeat(websocket, stop_event))
            try:
                while not stop_event.is_set():
                    try:
                        raw = await asyncio.wait_for(websocket.recv(), timeout=1)
                    except asyncio.TimeoutError:
                        continue

                    for snapshot in self.normalize_message(raw, tickers):
                        await on_snapshot(snapshot)
            except ConnectionClosed:
                raise
            finally:
                heartbeat_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await heartbeat_task

    async def _heartbeat(self, websocket: Any, stop_event: asyncio.Event) -> None:
        while not stop_event.is_set():
            await asyncio.sleep(HEARTBEAT_SECONDS)
            if stop_event.is_set():
                return
            await self.send_heartbeat(websocket)

    async def send_heartbeat(self, websocket: Any) -> None:
        await websocket.ping()

    async def fetch_snapshots(self, tickers: list[str]) -> list[FundingRateSnapshot]:
        semaphore = asyncio.Semaphore(REST_CONCURRENCY_LIMIT)

        async def guarded_fetch(client: httpx.AsyncClient, ticker: str) -> FundingRateSnapshot:
            async with semaphore:
                return await self.fetch_snapshot(client, ticker)

        async with httpx.AsyncClient(timeout=REST_TIMEOUT_SECONDS) as client:
            return await asyncio.gather(*(guarded_fetch(client, ticker) for ticker in tickers))

    @abstractmethod
    def websocket_url(self, tickers: list[str]) -> str:
        raise NotImplementedError

    async def subscribe(self, websocket: Any, tickers: list[str]) -> None:
        return None

    @abstractmethod
    def normalize_message(self, raw: str | bytes, tickers: list[str]) -> list[FundingRateSnapshot]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_snapshot(self, client: httpx.AsyncClient, ticker: str) -> FundingRateSnapshot:
        raise NotImplementedError


def json_loads(raw: str | bytes) -> dict[str, Any]:
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    return json.loads(raw)
