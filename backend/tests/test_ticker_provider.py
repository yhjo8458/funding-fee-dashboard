from backend.app.ticker_provider import (
    AllTickerProvider,
    extract_all_binance_tickers,
    extract_all_okx_tickers,
    extract_base_asset,
    extract_quote_volume_rank,
)
from backend.app.market_data import MarketCapInfo


def test_extract_base_asset_filters_non_crypto_symbols():
    assert extract_base_asset("BTCUSDT") == "BTC"
    assert extract_base_asset("USDCUSDT") is None
    assert extract_base_asset("BTCUSD") is None


def test_extract_quote_volume_rank_uses_valid_usdt_symbols():
    records = [
        {"symbol": "ETHUSDT", "quoteVolume": "200", "lastPrice": "3000"},
        {"symbol": "BTCUSDT", "quoteVolume": "500", "lastPrice": "60000"},
        {"symbol": "USDCUSDT", "quoteVolume": "999", "lastPrice": "1"},
        {"symbol": "SOLUSDT", "quoteVolume": "300", "lastPrice": "150"},
        {"symbol": "BROKENUSDT", "quoteVolume": "", "lastPrice": "1"},
    ]

    rank = extract_quote_volume_rank(records)

    assert rank == {"BTC": 500, "ETH": 200, "SOL": 300}


def test_extract_all_binance_tickers_filters_to_trading_coin_perpetuals():
    payload = {
        "symbols": [
            {
                "symbol": "BTCUSDT",
                "baseAsset": "BTC",
                "quoteAsset": "USDT",
                "contractType": "PERPETUAL",
                "status": "TRADING",
                "underlyingType": "COIN",
            },
            {
                "symbol": "XAUUSDT",
                "baseAsset": "XAU",
                "quoteAsset": "USDT",
                "contractType": "TRADIFI_PERPETUAL",
                "status": "TRADING",
                "underlyingType": "COMMODITY",
            },
            {
                "symbol": "ETHUSDC",
                "baseAsset": "ETH",
                "quoteAsset": "USDC",
                "contractType": "PERPETUAL",
                "status": "TRADING",
                "underlyingType": "COIN",
            },
        ]
    }

    assert extract_all_binance_tickers(payload) == {"BTC"}


def test_extract_all_okx_tickers_filters_to_crypto_swaps():
    payload = {
        "data": [
            {
                "instId": "BTC-USDT-SWAP",
                "ctType": "linear",
                "settleCcy": "USDT",
                "state": "live",
                "instCategory": "1",
            },
            {
                "instId": "AAPL-USDT-SWAP",
                "ctType": "linear",
                "settleCcy": "USDT",
                "state": "live",
                "instCategory": "3",
            },
            {
                "instId": "XAU-USDT-SWAP",
                "ctType": "linear",
                "settleCcy": "USDT",
                "state": "live",
                "instCategory": "4",
            },
        ]
    }

    assert extract_all_okx_tickers(payload) == {"BTC"}


def test_ticker_universe_orders_binance_volume_first():
    provider = AllTickerProvider()
    universe = provider._build_universe(
        {
            "binance": {"BTC", "ETH"},
            "okx": {"SOL"},
            "bybit": set(),
            "bitget": set(),
            "gate": set(),
        },
        {"ETH": 200, "BTC": 500},
        {"SOL": MarketCapInfo(900, 5), "BTC": MarketCapInfo(700, 1), "ETH": MarketCapInfo(800, 2)},
    )

    assert [ticker.base_asset for ticker in universe.tickers] == ["SOL", "ETH", "BTC"]
    assert universe.tickers[0].market_cap == 900
    assert universe.supported_by_exchange["okx"] == {"SOL"}
