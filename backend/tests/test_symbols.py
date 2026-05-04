from backend.app.symbols import to_exchange_symbol


def test_exchange_symbol_mapping():
    assert to_exchange_symbol("binance", "BTC") == "BTCUSDT"
    assert to_exchange_symbol("okx", "BTC") == "BTC-USDT-SWAP"
    assert to_exchange_symbol("bybit", "BTC") == "BTCUSDT"
    assert to_exchange_symbol("bitget", "BTC") == "BTCUSDT"
    assert to_exchange_symbol("gate", "BTC") == "BTC_USDT"
