from datetime import UTC, datetime, timedelta

from coinglass_monitor.config import AppConfig
from coinglass_monitor.service import AnalysisService


class FakeProvider:
    def fetch_coin_state(self, symbol):
        return {
            "symbol": symbol,
            "price": 100.0,
            "closes": [100 + i for i in range(30)],
            "volume_series": [10 + i for i in range(30)],
            "open_interest": 1000.0,
            "open_interest_change_pct": 2.0,
            "long_short_ratio": 1.1,
            "liquidation_bias": 0.2,
        }

    def fetch_price_window(self, symbol, interval="5m", limit=24):
        return [100.0, 101.0, 103.0, 105.5]


class StrongTradeProvider:
    def fetch_coin_state(self, symbol):
        return {
            "symbol": symbol,
            "price": 100.0,
            "closes": [90.0 + i for i in range(30)],
            "volume_series": [10.0 + i for i in range(29)] + [100.0],
            "open_interest": 1000.0,
            "open_interest_change_pct": 10.0,
            "long_short_ratio": 1.8,
            "liquidation_bias": 0.5,
        }

    def fetch_price_window(self, symbol, interval="5m", limit=24):
        return [100.0, 101.0, 103.0, 105.5]


class FakeLLMReviewer:
    def refine_prediction(self, symbol, snapshot, prediction):
        updated = dict(prediction)
        horizons = {}
        for horizon_name, horizon in prediction["horizons"].items():
            next_horizon = dict(horizon)
            next_horizon["direction"] = "range"
            next_horizon["bias_direction"] = "down"
            next_horizon["llm_reason"] = "信号冲突，先观望"
            horizons[horizon_name] = next_horizon
        updated["horizons"] = horizons
        updated["llm_review"] = {"enabled": True, "summary": "LLM 认为当前不宜追单", "trade_veto": True}
        return updated


class ForceOpenReviewer:
    def refine_prediction(self, symbol, snapshot, prediction):
        updated = dict(prediction)
        horizons = {}
        for horizon_name, horizon in prediction["horizons"].items():
            next_horizon = dict(horizon)
            next_horizon["direction"] = "up"
            next_horizon["bias_direction"] = "up"
            next_horizon["target_price"] = snapshot["price"] * 1.02
            next_horizon["probabilities"] = {"up": 0.75, "down": 0.1, "range": 0.15}
            next_horizon["confluence_passed"] = True
            next_horizon["reward_risk_passed"] = True
            horizons[horizon_name] = next_horizon
        updated["horizons"] = horizons
        updated["llm_review"] = {"enabled": True, "summary": "LLM 允许开仓", "trade_veto": False}
        return updated


class FakeNotifier:
    def __init__(self):
        self.messages = []

    def send_text(self, message: str) -> None:
        self.messages.append(message)


def _build_config(tmp_path, **overrides):
    values = {
        "DATA_DIR": str(tmp_path),
        "SQLITE_PATH": str(tmp_path / "monitor.db"),
        "SNAPSHOT_DIR": str(tmp_path / "snapshots"),
        "SUMMARY_INTERVAL_SECONDS": "1800",
        "STRONG_SIGNAL_THRESHOLD": "0.72",
        "STRONG_SIGNAL_COOLDOWN_SECONDS": "900",
    }
    values.update({key: str(value) for key, value in overrides.items()})
    return AppConfig.from_mapping(values)


def test_service_run_once_returns_three_coin_results(tmp_path):
    service = AnalysisService(data_dir=tmp_path, provider=FakeProvider(), notifier=None)
    result = service.run_once()
    assert len(result["coins"]) == 3


def test_service_evaluates_due_predictions_from_history(tmp_path):
    service = AnalysisService(data_dir=tmp_path, provider=FakeProvider(), notifier=None)
    service.storage.save_prediction(
        prediction_id="pred-1",
        run_id="run-1",
        created_at=(datetime.now(UTC) - timedelta(hours=3)).isoformat(),
        symbol="BTCUSDT",
        horizon="2h",
        variant="baseline",
        entry_price=100.0,
        direction="up",
        target_price=105.0,
        probabilities={"up": 0.7, "down": 0.2, "range": 0.1},
    )

    result = service.run_once()
    assert len(result["evaluations"]) == 1
    assert result["evaluations"][0]["symbol"] == "BTCUSDT"
    assert result["evaluations"][0]["target_hit"] is True


def test_service_closes_due_active_trade(tmp_path):
    service = AnalysisService(data_dir=tmp_path, provider=FakeProvider(), notifier=None)
    service.storage.save_trade(
        trade_id="trade-1",
        run_id="run-1",
        created_at=(datetime.now(UTC) - timedelta(hours=3)).isoformat(),
        trade={
            "symbol": "BTCUSDT",
            "direction": "up",
            "entry_price": 100.0,
            "target_price": 103.0,
            "stop_loss": 98.0,
            "liquidation_price": 99.0,
            "margin": 10.0,
            "leverage": 100,
            "notional": 1000.0,
        },
    )
    result = service.run_once()
    assert len(result["closed_trades"]) == 1
    assert result["closed_trades"][0]["status"] == "take_profit"


def test_service_applies_llm_review_before_summary_and_trade(tmp_path):
    service = AnalysisService(
        data_dir=tmp_path,
        provider=FakeProvider(),
        notifier=None,
        llm_reviewer=FakeLLMReviewer(),
    )
    result = service.run_once()
    first_coin = result["coins"][0]
    assert first_coin["prediction"]["2h"]["direction"] == "range"
    assert first_coin["prediction"]["2h"]["llm_reason"] == "信号冲突，先观望"
    assert "观望" in first_coin["summary"]
    assert first_coin["trade"] is None
    due_rows = service.storage.get_due_predictions(datetime.now(UTC) + timedelta(hours=5))
    variants = sorted((row["symbol"], row["horizon"], row["variant"]) for row in due_rows if row["symbol"] == "BTCUSDT")
    assert ("BTCUSDT", "2h", "baseline") in variants
    assert ("BTCUSDT", "2h", "final") in variants


def test_service_message_mentions_open_and_closed_trades(tmp_path):
    service = AnalysisService(
        data_dir=tmp_path,
        provider=StrongTradeProvider(),
        notifier=None,
        llm_reviewer=ForceOpenReviewer(),
    )
    service.storage.save_trade(
        trade_id="trade-1",
        run_id="run-1",
        created_at=(datetime.now(UTC) - timedelta(hours=3)).isoformat(),
        trade={
            "symbol": "BTCUSDT",
            "direction": "up",
            "entry_price": 100.0,
            "target_price": 103.0,
            "stop_loss": 98.0,
            "liquidation_price": 99.0,
            "margin": 10.0,
            "leverage": 100,
            "notional": 1000.0,
        },
    )
    result = service.run_once()
    assert "模拟开仓" in result["message"]
    assert "模拟平仓" in result["message"]


def test_service_skips_regular_notification_within_summary_window(tmp_path):
    notifier = FakeNotifier()
    config = _build_config(tmp_path)
    service = AnalysisService(data_dir=tmp_path, provider=FakeProvider(), notifier=notifier, config=config)

    first = service.run_once()
    second = service.run_once()

    assert first["notification"]["sent"] is True
    assert first["notification"]["reason"] == "summary"
    assert second["notification"]["sent"] is False
    assert second["notification"]["reason"] == "throttled"
    assert len(notifier.messages) == 1


def test_service_sends_immediate_notification_for_strong_signal(tmp_path):
    notifier = FakeNotifier()
    config = _build_config(tmp_path, STRONG_SIGNAL_THRESHOLD="0.72")
    service = AnalysisService(
        data_dir=tmp_path,
        provider=StrongTradeProvider(),
        notifier=notifier,
        config=config,
        llm_reviewer=ForceOpenReviewer(),
    )

    first = service.run_once()
    second = service.run_once()

    assert first["notification"]["sent"] is True
    assert first["notification"]["reason"] == "strong_signal"
    assert second["notification"]["sent"] is False
    assert second["notification"]["reason"] == "strong_signal_cooldown"
    assert len(notifier.messages) == 1


def test_service_sends_regular_summary_again_after_interval(tmp_path):
    notifier = FakeNotifier()
    config = _build_config(tmp_path)
    service = AnalysisService(data_dir=tmp_path, provider=FakeProvider(), notifier=notifier, config=config)

    first = service.run_once()
    last_sent = datetime.now(UTC) - timedelta(seconds=config.summary_interval_seconds + 5)
    service.storage.set_runtime_state("last_summary_sent_at", last_sent.isoformat())
    second = service.run_once()

    assert first["notification"]["sent"] is True
    assert second["notification"]["sent"] is True
    assert second["notification"]["reason"] == "summary"
    assert len(notifier.messages) == 2
