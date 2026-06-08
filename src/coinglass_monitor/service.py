from __future__ import annotations

from datetime import UTC, datetime
import logging
import math
from pathlib import Path
from uuid import uuid4

from coinglass_monitor.config import AppConfig
from coinglass_monitor.evaluator import evaluate_prediction
from coinglass_monitor.indicators import bollinger_bands, macd, pct_change, sma, volume_ratio
from coinglass_monitor.narrator import summarize_prediction
from coinglass_monitor.notifier import DingTalkNotifier, build_dingtalk_message
from coinglass_monitor.paper_trader import close_trade, maybe_open_trade
from coinglass_monitor.predictor import build_prediction
from coinglass_monitor.storage import Storage


logger = logging.getLogger(__name__)


class AnalysisService:
    def __init__(self, data_dir: Path, provider, notifier=None, config: AppConfig | None = None, enricher=None, llm_reviewer=None):
        self.provider = provider
        self.enricher = enricher
        self.llm_reviewer = llm_reviewer
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.config = config or AppConfig.from_mapping(
            {
                "DATA_DIR": str(self.data_dir),
                "SQLITE_PATH": str(self.data_dir / "monitor.db"),
                "SNAPSHOT_DIR": str(self.data_dir / "snapshots"),
            }
        )
        self.storage = Storage(self.config.sqlite_path, self.config.snapshot_dir)
        self.notifier = notifier

    def _build_snapshot(self, raw_state: dict[str, object]) -> dict[str, object]:
        closes = [float(value) for value in raw_state["closes"]]
        volumes = [float(value) for value in raw_state["volume_series"]]
        price = float(raw_state["price"])
        ma20 = sma(closes, 20)
        boll_mid, boll_upper, boll_lower = bollinger_bands(closes, window=20, multiplier=2.0)
        macd_line, signal_line, histogram = macd(closes)
        boll_range = boll_upper - boll_lower
        if boll_range == 0:
            boll_position = 0.5
        else:
            boll_position = (price - boll_lower) / boll_range
        snapshot = {
            "symbol": raw_state["symbol"],
            "price": price,
            "closes": closes,
            "volume_series": volumes,
            "open_interest": float(raw_state["open_interest"]),
            "open_interest_change_pct": float(raw_state["open_interest_change_pct"]),
            "long_short_ratio": float(raw_state["long_short_ratio"]),
            "liquidation_bias": float(raw_state["liquidation_bias"]),
            "funding_rate": float(raw_state.get("funding_rate", 0.0)),
            "source": raw_state.get("source", ""),
            "metadata": raw_state.get("metadata", {}),
            "macd_line": macd_line,
            "macd_signal": signal_line,
            "macd_histogram": histogram,
            "ma20": ma20,
            "ma20_gap_pct": pct_change(price, ma20),
            "boll_mid": boll_mid,
            "boll_upper": boll_upper,
            "boll_lower": boll_lower,
            "boll_position": boll_position,
            "volume_ratio": volume_ratio(volumes),
        }
        if self.enricher is not None:
            snapshot = self.enricher.enrich(snapshot)
        return snapshot

    def run_once(self, dry_run: bool = False) -> dict[str, object]:
        coin_results: list[dict[str, object]] = []
        evaluations = self._evaluate_due_predictions()
        closed_trades = self._close_due_trades()
        now = datetime.now(UTC)
        created_at = now.isoformat()
        run_id = uuid4().hex
        for symbol in self.config.symbols:
            logger.info("Collecting market state for %s", symbol)
            raw_state = self.provider.fetch_coin_state(symbol)
            snapshot = self._build_snapshot(raw_state)
            baseline_prediction = build_prediction(snapshot)
            prediction = baseline_prediction
            if self.llm_reviewer is not None:
                prediction = self.llm_reviewer.refine_prediction(symbol, snapshot, prediction)
            summary = summarize_prediction(symbol, snapshot["price"], prediction)
            trade = maybe_open_trade(1000.0, symbol, snapshot["price"], prediction, self.config.prediction_threshold)
            if trade is not None:
                self.storage.save_trade(
                    trade_id=f"{run_id}:{symbol}",
                    run_id=run_id,
                    created_at=created_at,
                    trade=trade,
                )
            self._save_predictions(run_id, created_at, symbol, snapshot["price"], baseline_prediction, variant="baseline")
            self._save_predictions(run_id, created_at, symbol, snapshot["price"], prediction, variant="final")
            coin_results.append(
                {
                    "symbol": symbol,
                    "price": snapshot["price"],
                    "summary": summary,
                    "snapshot": snapshot,
                    "baseline_prediction": baseline_prediction["horizons"],
                    "prediction": prediction["horizons"],
                    "llm_review": prediction.get("llm_review", {}),
                    "trade": trade,
                }
            )

        payload = {"created_at": created_at, "coins": coin_results, "evaluations": evaluations, "closed_trades": closed_trades}
        self.storage.save_run(run_id, created_at, payload)
        message = build_dingtalk_message(coin_results, evaluations, closed_trades)
        notification = self._build_notification_plan(coin_results, now)
        if self.notifier and not dry_run and notification["sent"]:
            self.notifier.send_text(message)
            self._record_notification_state(coin_results, now, notification["reason"])
        payload["notification"] = notification
        payload["message"] = message
        payload["run_id"] = run_id
        logger.info("Completed analysis run %s with %s coins, %s evaluations, %s closed trades", run_id, len(coin_results), len(evaluations), len(closed_trades))
        return payload

    def _save_predictions(self, run_id: str, created_at: str, symbol: str, entry_price: float, prediction: dict[str, object], variant: str) -> None:
        for horizon_name, horizon_payload in prediction["horizons"].items():
            self.storage.save_prediction(
                prediction_id=f"{run_id}:{symbol}:{horizon_name}:{variant}",
                run_id=run_id,
                created_at=created_at,
                symbol=symbol,
                horizon=horizon_name,
                variant=variant,
                entry_price=entry_price,
                direction=horizon_payload["direction"],
                target_price=float(horizon_payload["target_price"]),
                probabilities=horizon_payload["probabilities"],
            )

    def _evaluate_due_predictions(self) -> list[dict[str, object]]:
        evaluations: list[dict[str, object]] = []
        due_predictions = self.storage.get_due_predictions(datetime.now(UTC))
        for row in due_predictions:
            interval = "15m"
            limit = {"1h": 4, "2h": 8, "4h": 16}[row["horizon"]]
            observed_prices = self.provider.fetch_price_window(row["symbol"], interval=interval, limit=limit)
            evaluation = evaluate_prediction(
                prediction={
                    "symbol": row["symbol"],
                    "entry_price": row["entry_price"],
                    "horizon": row["horizon"],
                    "variant": row["variant"],
                    "direction": row["direction"],
                    "target_price": row["target_price"],
                    "probabilities": row["probabilities"],
                },
                observed_prices=observed_prices,
            )
            self.storage.save_evaluation(row["prediction_id"], datetime.now(UTC), evaluation)
            evaluations.append(evaluation)
        return evaluations

    def _close_due_trades(self) -> list[dict[str, object]]:
        closed_rows: list[dict[str, object]] = []
        active_trades = self.storage.get_active_trades()
        now = datetime.now(UTC)
        for row in active_trades:
            created_at = datetime.fromisoformat(row["created_at"])
            due_at = datetime.fromisoformat(row["due_at"])
            elapsed_seconds = max(900, (now - created_at).total_seconds())
            limit = min(8, max(2, math.ceil(elapsed_seconds / 900)))
            observed_prices = self.provider.fetch_price_window(row["symbol"], interval="15m", limit=limit)
            close_payload = close_trade(row["trade"], observed_prices, close_reason="2h", due=now >= due_at)
            if close_payload is None:
                continue
            close_payload["symbol"] = row["symbol"]
            self.storage.close_trade(row["trade_id"], now, close_payload)
            closed_rows.append(close_payload)
        return closed_rows

    def _build_notification_plan(self, coin_results: list[dict[str, object]], now: datetime) -> dict[str, object]:
        strong_symbols = self._strong_signal_symbols(coin_results)
        if strong_symbols:
            cooled_down = [
                symbol for symbol in strong_symbols if self._strong_signal_allowed(symbol, now)
            ]
            if cooled_down:
                return {"sent": True, "reason": "strong_signal", "symbols": cooled_down}
            return {"sent": False, "reason": "strong_signal_cooldown", "symbols": strong_symbols}

        last_summary_sent_at = self.storage.get_runtime_state("last_summary_sent_at")
        if last_summary_sent_at is None:
            return {"sent": True, "reason": "summary", "symbols": []}
        elapsed_seconds = (now - datetime.fromisoformat(last_summary_sent_at)).total_seconds()
        if elapsed_seconds >= self.config.summary_interval_seconds:
            return {"sent": True, "reason": "summary", "symbols": []}
        return {"sent": False, "reason": "throttled", "symbols": []}

    def _strong_signal_symbols(self, coin_results: list[dict[str, object]]) -> list[str]:
        strong_symbols: list[str] = []
        for run in coin_results:
            horizon = run["prediction"]["2h"]
            direction = str(horizon.get("direction", "range"))
            probabilities = horizon.get("probabilities", {})
            directional_probability = max(float(probabilities.get("up", 0.0)), float(probabilities.get("down", 0.0)))
            if direction in {"up", "down"} and directional_probability >= self.config.strong_signal_threshold:
                strong_symbols.append(run["symbol"])
        return strong_symbols

    def _strong_signal_allowed(self, symbol: str, now: datetime) -> bool:
        state_key = f"last_strong_signal_sent_at:{symbol}"
        last_sent_at = self.storage.get_runtime_state(state_key)
        if last_sent_at is None:
            return True
        elapsed_seconds = (now - datetime.fromisoformat(last_sent_at)).total_seconds()
        return elapsed_seconds >= self.config.strong_signal_cooldown_seconds

    def _record_notification_state(self, coin_results: list[dict[str, object]], now: datetime, reason: str) -> None:
        if reason == "summary":
            self.storage.set_runtime_state("last_summary_sent_at", now.isoformat())
            return
        if reason == "strong_signal":
            for symbol in self._strong_signal_symbols(coin_results):
                self.storage.set_runtime_state(f"last_strong_signal_sent_at:{symbol}", now.isoformat())


def build_notifier(config: AppConfig):
    if not config.dingtalk_webhook:
        return None
    return DingTalkNotifier(config.dingtalk_webhook, config.dingtalk_secret)
