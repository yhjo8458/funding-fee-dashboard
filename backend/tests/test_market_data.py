from backend.app.market_data import build_market_cap_lookup, normalize_market_symbol


def test_normalize_market_symbol_strips_contract_multiplier_prefixes():
    assert normalize_market_symbol("1000PEPE") == "PEPE"
    assert normalize_market_symbol("1000000BABYDOGE") == "BABYDOGE"
    assert normalize_market_symbol("BTC") == "BTC"


def test_build_market_cap_lookup_keeps_highest_ranked_symbol_first():
    lookup = build_market_cap_lookup(
        [
            [
                {"symbol": "btc", "market_cap": 1_000_000, "market_cap_rank": 1},
                {"symbol": "btc", "market_cap": 1_000, "market_cap_rank": 999},
                {"symbol": "eth", "market_cap": 500_000, "market_cap_rank": 2},
            ]
        ]
    )

    assert lookup["BTC"].market_cap == 1_000_000
    assert lookup["BTC"].market_cap_rank == 1
    assert lookup["ETH"].market_cap == 500_000
