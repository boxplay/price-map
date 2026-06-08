from coinglass_monitor.predictor import build_prediction


def test_bullish_inputs_produce_upward_two_hour_bias():
    snapshot = {
        "symbol": "BTCUSDT",
        "price": 100.0,
        "macd_histogram": 1.5,
        "ma20_gap_pct": 2.0,
        "boll_position": 0.8,
        "volume_ratio": 1.4,
        "open_interest_change_pct": 3.0,
        "long_short_ratio": 1.2,
        "liquidation_bias": 0.6,
    }
    prediction = build_prediction(snapshot)
    assert prediction["horizons"]["2h"]["direction"] == "up"
    assert prediction["horizons"]["2h"]["probabilities"]["up"] > 0.5


def test_mixed_inputs_fall_back_to_range_when_top_probability_is_weak():
    snapshot = {
        "symbol": "ETHUSDT",
        "price": 100.0,
        "macd_histogram": 1.2,
        "ma20_gap_pct": -0.5,
        "boll_position": 0.58,
        "volume_ratio": 0.95,
        "open_interest_change_pct": 1.5,
        "long_short_ratio": 1.08,
        "liquidation_bias": -0.2,
    }
    prediction = build_prediction(snapshot)
    assert prediction["horizons"]["2h"]["probabilities"]["down"] < 0.55
    assert prediction["horizons"]["2h"]["direction"] == "range"
    assert prediction["horizons"]["2h"]["bias_direction"] == "down"
