from coinglass_monitor.strategy_learner import summarize_history


def test_strategy_summary_flags_repeated_overconfidence():
    summary = summarize_history(
        [
            {"symbol": "BTCUSDT", "direction_correct": False, "predicted_up_probability": 0.8},
            {"symbol": "BTCUSDT", "direction_correct": False, "predicted_up_probability": 0.75},
        ]
    )
    assert summary["overconfidence_flags"] == 2
