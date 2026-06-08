import json

from coinglass_monitor.notifier import DingTalkNotifier, build_dingtalk_message


def test_dingtalk_message_groups_output_by_coin():
    message = build_dingtalk_message(
        runs=[
            {
                "symbol": "BTCUSDT",
                "price": 100.0,
                "summary": "偏多",
                "snapshot": {
                    "funding_rate": -0.0012,
                    "open_interest": 1200000000.0,
                    "open_interest_change_pct": 1.8,
                    "long_short_ratio": 1.23,
                    "metadata": {
                        "coinalyze_liquidation_totals": {
                            "long_usd": 240000.0,
                            "short_usd": 560000.0,
                        }
                    },
                },
                "prediction": {
                    "1h": {
                        "direction": "up",
                        "probabilities": {"up": 0.66, "down": 0.14, "range": 0.20},
                        "bullish_target": 101.0,
                        "bearish_target": 99.0,
                    },
                    "2h": {
                        "direction": "up",
                        "probabilities": {"up": 0.71, "down": 0.12, "range": 0.17},
                        "bullish_target": 102.0,
                        "bearish_target": 98.0,
                    },
                    "4h": {
                        "direction": "up",
                        "probabilities": {"up": 0.73, "down": 0.10, "range": 0.17},
                        "bullish_target": 103.6,
                        "bearish_target": 96.4,
                    },
                },
            }
        ],
        evaluations=[
            {
                "symbol": "BTCUSDT",
                "horizon": "1h",
                "variant": "final",
                "direction_correct": True,
                "target_hit": False,
                "probability_grade": "well_calibrated",
                "close_price": 101.0,
            }
        ],
        closed_trades=[],
    )
    assert "BTCUSDT" in message
    assert "2h 主判断：偏多" in message
    assert "1h/4h 参考" in message
    assert "清算压力" in message
    assert "上方空头清算压力偏重" in message
    assert "最近一次复盘" in message
    assert "概率评级：well_calibrated" in message


def test_dingtalk_message_summarizes_old_evaluations_instead_of_listing_all():
    message = build_dingtalk_message(
        runs=[
            {
                "symbol": "BTCUSDT",
                "price": 100.0,
                "summary": "偏空",
                "snapshot": {"metadata": {}},
                "prediction": {
                    "1h": {"direction": "down", "probabilities": {"up": 0.2, "down": 0.6, "range": 0.2}},
                    "2h": {
                        "direction": "down",
                        "probabilities": {"up": 0.2, "down": 0.6, "range": 0.2},
                        "bullish_target": 102.0,
                        "bearish_target": 98.0,
                    },
                    "4h": {"direction": "down", "probabilities": {"up": 0.2, "down": 0.6, "range": 0.2}},
                },
            }
        ],
        evaluations=[
            {
                "symbol": "BTCUSDT",
                "horizon": "1h",
                "variant": "baseline",
                "direction_correct": False,
                "target_hit": False,
                "probability_grade": "overconfident",
                "close_price": 99.0,
            },
            {
                "symbol": "ETHUSDT",
                "horizon": "1h",
                "variant": "final",
                "direction_correct": True,
                "target_hit": True,
                "probability_grade": "well_calibrated",
                "close_price": 101.0,
            },
            {
                "symbol": "BTCUSDT",
                "horizon": "1h",
                "variant": "final",
                "direction_correct": True,
                "target_hit": False,
                "probability_grade": "well_calibrated",
                "close_price": 102.0,
            },
        ],
        closed_trades=[],
    )
    assert "BTCUSDT 最近一次 1h 复盘" in message
    assert "ETHUSDT 1h" not in message
    assert "历史复盘汇总" in message
    assert "baseline" in message
    assert "final" in message
    assert "成功率" in message
    assert "失败率" in message


def test_dingtalk_message_prefers_final_variant_in_latest_review():
    message = build_dingtalk_message(
        runs=[
            {
                "symbol": "ETHUSDT",
                "price": 100.0,
                "summary": "观望",
                "snapshot": {"metadata": {}},
                "prediction": {
                    "1h": {"direction": "range", "probabilities": {"up": 0.3, "down": 0.4, "range": 0.3}},
                    "2h": {"direction": "range", "probabilities": {"up": 0.3, "down": 0.4, "range": 0.3}, "bullish_target": 101.0, "bearish_target": 99.0},
                    "4h": {"direction": "range", "probabilities": {"up": 0.3, "down": 0.4, "range": 0.3}},
                },
            }
        ],
        evaluations=[
            {
                "symbol": "ETHUSDT",
                "horizon": "1h",
                "variant": "baseline",
                "direction_correct": False,
                "target_hit": False,
                "probability_grade": "overconfident",
                "close_price": 99.0,
            },
            {
                "symbol": "ETHUSDT",
                "horizon": "1h",
                "variant": "final",
                "direction_correct": True,
                "target_hit": False,
                "probability_grade": "well_calibrated",
                "close_price": 100.5,
            },
        ],
        closed_trades=[],
    )
    assert "ETHUSDT 最近一次 1h 复盘（final）" in message
    assert "ETHUSDT 最近一次 1h 复盘（baseline）" not in message


def test_dingtalk_message_uses_watchword_for_non_actionable_bias():
    message = build_dingtalk_message(
        runs=[
            {
                "symbol": "ETHUSDT",
                "price": 100.0,
                "summary": "观望",
                "snapshot": {"metadata": {}},
                "prediction": {
                    "1h": {
                        "direction": "range",
                        "bias_direction": "down",
                        "probabilities": {"up": 0.33, "down": 0.46, "range": 0.21},
                        "bullish_target": 101.0,
                        "bearish_target": 99.0,
                    },
                    "2h": {
                        "direction": "range",
                        "bias_direction": "down",
                        "probabilities": {"up": 0.33, "down": 0.46, "range": 0.21},
                        "bullish_target": 102.0,
                        "bearish_target": 98.0,
                    },
                    "4h": {
                        "direction": "range",
                        "bias_direction": "down",
                        "probabilities": {"up": 0.33, "down": 0.46, "range": 0.21},
                        "bullish_target": 103.0,
                        "bearish_target": 97.0,
                    },
                },
            }
        ],
        evaluations=[],
        closed_trades=[],
    )
    assert "2h 主判断：观望（当前偏空，未达强信号阈值）" in message
    assert "概率分布：上涨 33.0% / 下跌 46.0% / 震荡 21.0%" in message


def test_dingtalk_message_includes_open_and_closed_trade_notifications():
    message = build_dingtalk_message(
        runs=[
            {
                "symbol": "SOLUSDT",
                "price": 100.0,
                "summary": "偏多",
                "snapshot": {"metadata": {}},
                "trade": {
                    "symbol": "SOLUSDT",
                    "direction": "up",
                    "entry_price": 100.0,
                    "target_price": 102.0,
                    "stop_loss": 98.0,
                    "liquidation_price": 99.0,
                    "leverage": 100,
                    "margin": 10.0,
                },
                "prediction": {
                    "1h": {"direction": "up", "probabilities": {"up": 0.7, "down": 0.1, "range": 0.2}},
                    "2h": {"direction": "up", "probabilities": {"up": 0.7, "down": 0.1, "range": 0.2}, "bullish_target": 102.0, "bearish_target": 98.0},
                    "4h": {"direction": "up", "probabilities": {"up": 0.7, "down": 0.1, "range": 0.2}},
                },
            }
        ],
        evaluations=[],
        closed_trades=[
            {
                "symbol": "BTCUSDT",
                "status": "take_profit",
                "exit_price": 105.0,
                "close_reason": "2h",
            }
        ],
    )
    assert "模拟开仓" in message
    assert "SOLUSDT 开多" in message
    assert "目标 102.0000" in message
    assert "模拟平仓" in message
    assert "BTCUSDT take_profit" in message
    assert "离场价 105.0000" in message


class FakeResponse:
    def __init__(self, payload: dict[str, object]):
        self.payload = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_dingtalk_notifier_raises_on_nonzero_errcode():
    notifier = DingTalkNotifier("https://example.com")

    def fake_opener(request, timeout=15):
        return FakeResponse({"errcode": 310000, "errmsg": "keywords not in content"})

    try:
        notifier.send_text("test", opener=fake_opener)
    except RuntimeError as exc:
        assert "310000" in str(exc)
        assert "keywords not in content" in str(exc)
    else:
        raise AssertionError("expected RuntimeError")
