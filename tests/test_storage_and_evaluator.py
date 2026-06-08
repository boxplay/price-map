from datetime import UTC, datetime, timedelta

from coinglass_monitor.evaluator import evaluate_prediction
from coinglass_monitor.storage import Storage


def test_evaluation_marks_correct_direction_and_target():
    result = evaluate_prediction(
        prediction={
            "symbol": "BTCUSDT",
            "entry_price": 100.0,
            "horizon": "2h",
            "variant": "baseline",
            "direction": "up",
            "target_price": 105.0,
            "probabilities": {"up": 0.7, "down": 0.2, "range": 0.1},
        },
        observed_prices=[100.0, 101.0, 103.0, 105.2],
    )
    assert result["direction_correct"] is True
    assert result["target_hit"] is True
    assert result["probability_grade"] == "well_calibrated"
    assert result["variant"] == "baseline"


def test_storage_returns_due_unevaluated_predictions(tmp_path):
    storage = Storage(tmp_path / "monitor.db", tmp_path / "snapshots")
    created_at = (datetime.now(UTC) - timedelta(hours=3)).isoformat()
    storage.save_prediction(
        prediction_id="pred-1",
        run_id="run-1",
        created_at=created_at,
        symbol="BTCUSDT",
        horizon="2h",
        variant="baseline",
        entry_price=100.0,
        direction="up",
        target_price=105.0,
        probabilities={"up": 0.7, "down": 0.2, "range": 0.1},
    )

    due_rows = storage.get_due_predictions(datetime.now(UTC))
    assert len(due_rows) == 1
    assert due_rows[0]["prediction_id"] == "pred-1"
    assert due_rows[0]["variant"] == "baseline"


def test_storage_returns_active_trades(tmp_path):
    storage = Storage(tmp_path / "monitor.db", tmp_path / "snapshots")
    storage.save_trade(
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
    active = storage.get_active_trades()
    assert len(active) == 1
    assert active[0]["trade_id"] == "trade-1"
