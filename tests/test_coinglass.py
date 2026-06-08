from coinglass_monitor.providers.coinglass import CoinglassEnricher


class FakeCoinglassClient:
    def get_subscription(self):
        return {"plan": "Standard"}

    def get_coins_markets(self):
        return [
            {
                "symbol": "BTC",
                "current_price": 101.0,
                "open_interest_usd": 12345.0,
                "open_interest_change_percent_15m": 2.5,
                "volume_change_usd_1h": 987.0,
                "price_change_percent_15m": 0.8,
            }
        ]

    def get_liquidation_history(self, symbol: str, interval: str = "15m", limit: int = 4):
        return [
            {"longLiquidationUsd": 100.0, "shortLiquidationUsd": 40.0},
            {"longLiquidationUsd": 80.0, "shortLiquidationUsd": 20.0},
        ]

    def get_liquidation_map(self, symbol: str, time_range: str = "1d"):
        return {"y": [90.0, 100.0, 110.0], "liq": [[0, 1, 5000.0], [1, 2, 2000.0]]}


def test_coinglass_enricher_adds_liquidation_context():
    enricher = CoinglassEnricher(client=FakeCoinglassClient())
    snapshot = {
        "symbol": "BTCUSDT",
        "price": 100.0,
        "open_interest": 1000.0,
        "open_interest_change_pct": 1.0,
        "long_short_ratio": 1.1,
        "liquidation_bias": 0.0,
        "metadata": {},
    }
    enriched = enricher.enrich(snapshot)
    assert enriched["open_interest"] == 12345.0
    assert enriched["liquidation_bias"] > 0
    assert enriched["metadata"]["coinglass_plan"] == "Standard"
    assert enriched["metadata"]["liquidation_map_available"] is True
