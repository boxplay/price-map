from coinglass_monitor.providers.composite import CompositeProvider


class BrokenProvider:
    name = "broken"

    def fetch_coin_state(self, symbol):
        raise RuntimeError("boom")


class GoodProvider:
    name = "good"

    def fetch_coin_state(self, symbol):
        return {"symbol": symbol, "price": 1.0}


def test_composite_provider_falls_back_to_next_provider():
    provider = CompositeProvider([BrokenProvider(), GoodProvider()])
    state = provider.fetch_coin_state("BTCUSDT")
    assert state["symbol"] == "BTCUSDT"
    assert state["price"] == 1.0
    assert state["source"] == "good"

