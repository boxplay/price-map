from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
import sqlite3


class Storage:
    def __init__(self, sqlite_path: Path, snapshot_dir: Path):
        self.sqlite_path = Path(sqlite_path)
        self.snapshot_dir = Path(snapshot_dir)
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.sqlite_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS analysis_runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS predictions (
                    prediction_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    due_at TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    horizon TEXT NOT NULL,
                    variant TEXT NOT NULL DEFAULT 'final',
                    entry_price REAL NOT NULL,
                    direction TEXT NOT NULL,
                    target_price REAL NOT NULL,
                    probabilities_json TEXT NOT NULL,
                    evaluated_at TEXT,
                    evaluation_json TEXT
                )
                """
            )
            columns = [row[1] for row in conn.execute("PRAGMA table_info(predictions)").fetchall()]
            if "variant" not in columns:
                conn.execute("ALTER TABLE predictions ADD COLUMN variant TEXT NOT NULL DEFAULT 'final'")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS paper_trades (
                    trade_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    due_at TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    status TEXT NOT NULL,
                    trade_json TEXT NOT NULL,
                    closed_at TEXT,
                    close_json TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runtime_state (
                    state_key TEXT PRIMARY KEY,
                    state_value TEXT NOT NULL
                )
                """
            )

    def save_run(self, run_id: str, created_at: str, payload: dict[str, object]) -> None:
        payload_json = json.dumps(payload, ensure_ascii=False)
        with sqlite3.connect(self.sqlite_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO analysis_runs (run_id, created_at, payload_json) VALUES (?, ?, ?)",
                (run_id, created_at, payload_json),
            )
        snapshot_path = self.snapshot_dir / f"{run_id}.json"
        snapshot_path.write_text(payload_json, encoding="utf-8")

    def save_prediction(
        self,
        prediction_id: str,
        run_id: str,
        created_at: str,
        symbol: str,
        horizon: str,
        variant: str,
        entry_price: float,
        direction: str,
        target_price: float,
        probabilities: dict[str, float],
    ) -> None:
        created_dt = datetime.fromisoformat(created_at)
        horizon_map = {"1h": timedelta(hours=1), "2h": timedelta(hours=2), "4h": timedelta(hours=4)}
        due_at = (created_dt + horizon_map[horizon]).astimezone(UTC).isoformat()
        with sqlite3.connect(self.sqlite_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO predictions (
                    prediction_id, run_id, created_at, due_at, symbol, horizon,
                    variant, entry_price, direction, target_price, probabilities_json,
                    evaluated_at, evaluation_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)
                """,
                (
                    prediction_id,
                    run_id,
                    created_at,
                    due_at,
                    symbol,
                    horizon,
                    variant,
                    entry_price,
                    direction,
                    target_price,
                    json.dumps(probabilities, ensure_ascii=False),
                ),
            )

    def get_due_predictions(self, now: datetime) -> list[dict[str, object]]:
        now_iso = now.astimezone(UTC).isoformat()
        with sqlite3.connect(self.sqlite_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT prediction_id, run_id, created_at, due_at, symbol, horizon, variant, entry_price,
                       direction, target_price, probabilities_json
                FROM predictions
                WHERE evaluated_at IS NULL AND due_at <= ?
                ORDER BY due_at ASC
                """,
                (now_iso,),
            ).fetchall()
        return [
            {
                "prediction_id": row["prediction_id"],
                "run_id": row["run_id"],
                "created_at": row["created_at"],
                "due_at": row["due_at"],
                "symbol": row["symbol"],
                "horizon": row["horizon"],
                "variant": row["variant"],
                "entry_price": row["entry_price"],
                "direction": row["direction"],
                "target_price": row["target_price"],
                "probabilities": json.loads(row["probabilities_json"]),
            }
            for row in rows
        ]

    def save_evaluation(self, prediction_id: str, evaluated_at: datetime, evaluation: dict[str, object]) -> None:
        with sqlite3.connect(self.sqlite_path) as conn:
            conn.execute(
                """
                UPDATE predictions
                SET evaluated_at = ?, evaluation_json = ?
                WHERE prediction_id = ?
                """,
                (evaluated_at.astimezone(UTC).isoformat(), json.dumps(evaluation, ensure_ascii=False), prediction_id),
            )

    def save_trade(self, trade_id: str, run_id: str, created_at: str, trade: dict[str, object]) -> None:
        created_dt = datetime.fromisoformat(created_at)
        due_at = (created_dt + timedelta(hours=2)).astimezone(UTC).isoformat()
        with sqlite3.connect(self.sqlite_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO paper_trades (
                    trade_id, run_id, created_at, due_at, symbol, status, trade_json, closed_at, close_json
                ) VALUES (?, ?, ?, ?, ?, 'open', ?, NULL, NULL)
                """,
                (trade_id, run_id, created_at, due_at, trade["symbol"], json.dumps(trade, ensure_ascii=False)),
            )

    def get_active_trades(self) -> list[dict[str, object]]:
        with sqlite3.connect(self.sqlite_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT trade_id, run_id, created_at, due_at, symbol, trade_json
                FROM paper_trades
                WHERE status = 'open'
                ORDER BY created_at ASC
                """
            ).fetchall()
        return [
            {
                "trade_id": row["trade_id"],
                "run_id": row["run_id"],
                "created_at": row["created_at"],
                "due_at": row["due_at"],
                "symbol": row["symbol"],
                "trade": json.loads(row["trade_json"]),
            }
            for row in rows
        ]

    def close_trade(self, trade_id: str, closed_at: datetime, close_payload: dict[str, object]) -> None:
        with sqlite3.connect(self.sqlite_path) as conn:
            conn.execute(
                """
                UPDATE paper_trades
                SET status = ?, closed_at = ?, close_json = ?
                WHERE trade_id = ?
                """,
                (
                    close_payload["status"],
                    closed_at.astimezone(UTC).isoformat(),
                    json.dumps(close_payload, ensure_ascii=False),
                    trade_id,
                ),
            )

    def get_runtime_state(self, key: str) -> str | None:
        with sqlite3.connect(self.sqlite_path) as conn:
            row = conn.execute(
                "SELECT state_value FROM runtime_state WHERE state_key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return None
        return str(row[0])

    def set_runtime_state(self, key: str, value: str) -> None:
        with sqlite3.connect(self.sqlite_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO runtime_state (state_key, state_value) VALUES (?, ?)",
                (key, value),
            )
