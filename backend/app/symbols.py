from __future__ import annotations


def to_exchange_symbol(exchange_id: str, base_asset: str) -> str:
    normalized = base_asset.upper()

    if exchange_id in {"binance", "bybit", "bitget"}:
        return f"{normalized}USDT"
    if exchange_id == "okx":
        return f"{normalized}-USDT-SWAP"
    if exchange_id == "gate":
        return f"{normalized}_USDT"

    raise ValueError(f"Unsupported exchange: {exchange_id}")


def build_symbol_to_ticker(exchange_id: str, tickers: list[str]) -> dict[str, str]:
    return {to_exchange_symbol(exchange_id, ticker): ticker for ticker in tickers}
