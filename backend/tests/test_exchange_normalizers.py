import json

from backend.app.exchanges.binance import BinanceAdapter
from backend.app.exchanges.base import create_snapshot


def test_create_snapshot_parses_numbers_and_second_timestamps():
    snapshot = create_snapshot(
        exchange_id="gate",
        ticker="BTC",
        exchange_symbol="BTC_USDT",
        rate="0.0001",
        next_funding_time=1_700_000_000,
        source="websocket",
    )

    assert snapshot.rate == 0.0001
    assert snapshot.next_funding_time == 1_700_000_000_000
    assert snapshot.status == "live"


def test_binance_websocket_normalizer():
    adapter = BinanceAdapter()
    raw = json.dumps(
        {
            "data": {
                "s": "BTCUSDT",
                "r": "0.00005",
                "T": 1_700_000_000_000,
                "E": 1_699_999_999_000,
            }
        }
    )

    snapshots = adapter.normalize_message(raw, ["BTC"])

    assert len(snapshots) == 1
    assert snapshots[0].ticker == "BTC"
    assert snapshots[0].rate == 0.00005
