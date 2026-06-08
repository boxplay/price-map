from coinglass_monitor.providers.coinalyze import CoinalyzeEnricher
from coinglass_monitor.providers.enrichment import SequentialEnricher


class FakeCoinalyzeClient:
    def get_open_interest_history(self, symbols, interval="15min", limit=2, convert_to_usd=True):
        return {
            symbols[0]: [
                {"value": 1234.0},
                {"value": 1200.0},
            ]
        }

    def get_funding_rate_history(self, symbols, interval="15min", limit=1):
        return {
            symbols[0]: [
                {"value": 0.0001},
            ]
        }

    def get_long_short_ratio_history(self, symbols, interval="15min", limit=1):
        return {
            symbols[0]: [
                {"value": 1.4},
            ]
        }

    def get_liquidation_history(self, symbols, interval="15min", limit=4):
        return {
            symbols[0]: [
                {"l": 100.0, "s": 25.0},
                {"l": 80.0, "s": 20.0},
            ]
        }


class FakeOverrideEnricher:
    def enrich(self, snapshot):
        result = dict(snapshot)
        result["open_interest"] = 999999.0
        result["metadata"] = dict(snapshot.get("metadata", {}))
        result["metadata"]["override_marker"] = True
        return result


class BrokenEnricher:
    def enrich(self, snapshot):
        raise RuntimeError("unauthorized")


def test_coinalyze_enricher_adds_core_derivatives_fields():
    enricher = CoinalyzeEnricher(client=FakeCoinalyzeClient(), market_symbol_overrides={"BTCUSDT": "BTCUSDT"})
    snapshot = {
        "symbol": "BTCUSDT",
        "price": 100.0,
        "open_interest": 1000.0,
        "open_interest_change_pct": 1.0,
        "long_short_ratio": 1.1,
        "liquidation_bias": 0.0,
        "funding_rate": 0.0,
        "metadata": {},
    }
    enriched = enricher.enrich(snapshot)
    assert enriched["open_interest"] == 1234.0
    assert enriched["open_interest_change_pct"] > 0
    assert enriched["long_short_ratio"] == 1.4
    assert enriched["funding_rate"] == 0.0001
    assert enriched["liquidation_bias"] > 0
    assert enriched["metadata"]["market_enrichment_source"] == "coinalyze"


def test_sequential_enricher_applies_coinalyze_first():
    base_snapshot = {
        "symbol": "BTCUSDT",
        "price": 100.0,
        "open_interest": 1000.0,
        "open_interest_change_pct": 1.0,
        "long_short_ratio": 1.1,
        "liquidation_bias": 0.0,
        "funding_rate": 0.0,
        "metadata": {},
    }
    enricher = SequentialEnricher(
        [
            CoinalyzeEnricher(client=FakeCoinalyzeClient(), market_symbol_overrides={"BTCUSDT": "BTCUSDT"}),
            FakeOverrideEnricher(),
        ]
    )
    enriched = enricher.enrich(base_snapshot)
    assert enriched["metadata"]["market_enrichment_source"] == "coinalyze"
    assert enriched["metadata"]["override_marker"] is True


def test_sequential_enricher_degrades_when_one_enricher_fails():
    base_snapshot = {
        "symbol": "BTCUSDT",
        "price": 100.0,
        "open_interest": 1000.0,
        "open_interest_change_pct": 1.0,
        "long_short_ratio": 1.1,
        "liquidation_bias": 0.0,
        "funding_rate": 0.0,
        "metadata": {},
    }
    enricher = SequentialEnricher([BrokenEnricher(), FakeOverrideEnricher()])
    enriched = enricher.enrich(base_snapshot)
    assert enriched["metadata"]["override_marker"] is True
