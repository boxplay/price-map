from coinglass_monitor.paper_trader import close_trade, maybe_open_trade


def test_trade_is_blocked_without_signal_quality():
    trade = maybe_open_trade(
        equity=1000.0,
        symbol="BTCUSDT",
        price=100.0,
        prediction={
            "horizons": {
                "2h": {
                    "direction": "up",
                    "probabilities": {"up": 0.61, "down": 0.2, "range": 0.19},
                    "target_price": 101.0,
                    "confidence": "medium",
                    "confluence_passed": False,
                    "reward_risk_passed": True,
                }
            }
        },
    )
    assert trade is None


def test_trade_is_blocked_for_range_direction_or_llm_veto():
    range_trade = maybe_open_trade(
        equity=1000.0,
        symbol="ETHUSDT",
        price=100.0,
        prediction={
            "horizons": {
                "2h": {
                    "direction": "range",
                    "probabilities": {"up": 0.2, "down": 0.3, "range": 0.5},
                    "target_price": 100.0,
                    "confidence": "low",
                    "confluence_passed": True,
                    "reward_risk_passed": True,
                }
            }
        },
    )
    assert range_trade is None

    veto_trade = maybe_open_trade(
        equity=1000.0,
        symbol="BTCUSDT",
        price=100.0,
        prediction={
            "llm_review": {"trade_veto": True, "trade_veto_reason": "高位追多风险大"},
            "horizons": {
                "2h": {
                    "direction": "up",
                    "probabilities": {"up": 0.75, "down": 0.1, "range": 0.15},
                    "target_price": 102.0,
                    "confidence": "high",
                    "confluence_passed": True,
                    "reward_risk_passed": True,
                }
            }
        },
    )
    assert veto_trade is None


def test_trade_closes_at_target_before_expiry():
    trade = {
        "symbol": "BTCUSDT",
        "direction": "up",
        "entry_price": 100.0,
        "target_price": 103.0,
        "stop_loss": 98.0,
        "liquidation_price": 99.0,
    }
    result = close_trade(trade, [100.0, 101.0, 103.2, 102.5], close_reason="2h")
    assert result["status"] == "take_profit"
    assert result["exit_price"] == 103.2
