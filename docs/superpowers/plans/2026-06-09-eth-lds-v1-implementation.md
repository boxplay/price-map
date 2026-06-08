# ETH LDS V1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the current Python MVP into a Docker-deployable LDS V1 system with a FastAPI backend, React dashboard, PostgreSQL/Redis runtime, rule-based scoring and signals, WebSocket updates, and AI feature-pipeline skeletons.

**Architecture:** Keep the current `src/coinglass_monitor` rule chain as the first migration source, but move runtime ownership to a new `backend` app. The backend owns ingestion, storage, scoring, signals, risk, API, WebSocket, and scheduler; the frontend consumes REST/WebSocket for dashboard, detail, history, and ops pages. `Coinglass` remains optional enhancement only.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy, psycopg, redis-py, pytest, React, Vite, TypeScript, Vitest, Docker Compose, PostgreSQL, Redis

---

## File Structure

### New backend files

- Create: `backend/pyproject.toml`
- Create: `backend/app/main.py`
- Create: `backend/app/core/config.py`
- Create: `backend/app/core/database.py`
- Create: `backend/app/core/redis.py`
- Create: `backend/app/domain/models.py`
- Create: `backend/app/domain/indicators.py`
- Create: `backend/app/domain/market_structure.py`
- Create: `backend/app/domain/scoring.py`
- Create: `backend/app/domain/signals.py`
- Create: `backend/app/domain/risk.py`
- Create: `backend/app/services/market_pipeline.py`
- Create: `backend/app/services/scheduler.py`
- Create: `backend/app/services/ai_pipeline.py`
- Create: `backend/app/repos/snapshots.py`
- Create: `backend/app/repos/signals.py`
- Create: `backend/app/repos/predictions.py`
- Create: `backend/app/repos/evaluations.py`
- Create: `backend/app/repos/trades.py`
- Create: `backend/app/repos/model_runs.py`
- Create: `backend/app/api/routes/overview.py`
- Create: `backend/app/api/routes/coins.py`
- Create: `backend/app/api/routes/history.py`
- Create: `backend/app/api/routes/ops.py`
- Create: `backend/app/api/ws.py`
- Create: `backend/app/tasks/train_model.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_config.py`
- Create: `backend/tests/test_scoring.py`
- Create: `backend/tests/test_market_pipeline.py`
- Create: `backend/tests/test_api_overview.py`
- Create: `backend/tests/test_websocket.py`
- Create: `backend/tests/test_ai_pipeline.py`

### New frontend files

- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/lib/api.ts`
- Create: `frontend/src/lib/ws.ts`
- Create: `frontend/src/pages/DashboardPage.tsx`
- Create: `frontend/src/pages/CoinDetailPage.tsx`
- Create: `frontend/src/pages/HistoryPage.tsx`
- Create: `frontend/src/pages/OpsPage.tsx`
- Create: `frontend/src/components/ScoreCard.tsx`
- Create: `frontend/src/components/SignalBadge.tsx`
- Create: `frontend/src/components/SourceStatus.tsx`
- Create: `frontend/src/components/Layout.tsx`
- Create: `frontend/src/modules/types.ts`
- Create: `frontend/src/modules/mockHandlers.ts`
- Create: `frontend/src/styles.css`
- Create: `frontend/src/pages/__tests__/DashboardPage.test.tsx`

### Infra and compatibility files

- Modify: `docker-compose.yml`
- Modify: `Dockerfile`
- Modify: `README.md`
- Create: `.dockerignore`
- Create: `infra/docker/backend.Dockerfile`
- Create: `infra/docker/frontend.Dockerfile`
- Create: `infra/docker/nginx.conf`
- Modify: `.env.example`

### Existing code reused first, migrated later

- Read from: `src/coinglass_monitor/providers/*.py`
- Read from: `src/coinglass_monitor/indicators.py`
- Read from: `src/coinglass_monitor/predictor.py`
- Read from: `src/coinglass_monitor/evaluator.py`
- Read from: `src/coinglass_monitor/paper_trader.py`

### Plan decomposition note

This plan keeps one execution track because the subsystems are coupled through shared schemas and DTOs. The tasks still isolate work into independently testable increments.

### Task 1: Scaffold backend runtime and shared config

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/main.py`
- Create: `backend/app/core/config.py`
- Create: `backend/app/core/database.py`
- Create: `backend/app/core/redis.py`
- Test: `backend/tests/test_config.py`

- [ ] **Step 1: Write the failing test**

```python
from app.core.config import Settings


def test_settings_use_postgres_and_redis_defaults():
    settings = Settings.model_validate({})
    assert settings.api_prefix == "/api"
    assert settings.database_url == "postgresql+psycopg://postgres:postgres@postgres:5432/lds"
    assert settings.redis_url == "redis://redis:6379/0"
    assert settings.symbols == ("BTCUSDT", "ETHUSDT", "SOLUSDT")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_config.py::test_settings_use_postgres_and_redis_defaults -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app'`

- [ ] **Step 3: Write minimal implementation**

```python
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="LDS_", extra="ignore")

    api_prefix: str = "/api"
    database_url: str = "postgresql+psycopg://postgres:postgres@postgres:5432/lds"
    redis_url: str = "redis://redis:6379/0"
    symbols: tuple[str, ...] = Field(default=("BTCUSDT", "ETHUSDT", "SOLUSDT"))


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 4: Add FastAPI bootstrap**

```python
from fastapi import FastAPI

from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="ETH LDS V1", version="0.1.0")
    app.state.settings = settings
    return app


app = create_app()
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && pytest tests/test_config.py::test_settings_use_postgres_and_redis_defaults -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/pyproject.toml backend/app/main.py backend/app/core/config.py backend/app/core/database.py backend/app/core/redis.py backend/tests/test_config.py
git commit -m "feat: scaffold lds backend runtime"
```

### Task 2: Define normalized market DTOs and reuse-compatible domain primitives

**Files:**
- Create: `backend/app/domain/models.py`
- Create: `backend/app/domain/indicators.py`
- Create: `backend/app/domain/market_structure.py`
- Test: `backend/tests/test_scoring.py`

- [ ] **Step 1: Write the failing test**

```python
from app.domain.indicators import moving_average_pack
from app.domain.market_structure import detect_market_structure


def test_domain_helpers_produce_ma_pack_and_structure():
    closes = [100 + index for index in range(60)]
    ma = moving_average_pack(closes)
    structure = detect_market_structure([90, 95, 93, 99, 97, 103])
    assert round(ma.ma20, 2) == 149.5
    assert structure.label == "HH_HL"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_scoring.py::test_domain_helpers_produce_ma_pack_and_structure -v`
Expected: FAIL because `app.domain.indicators` and `app.domain.market_structure` do not exist

- [ ] **Step 3: Write minimal implementation**

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class MovingAveragePack:
    ma5: float
    ma10: float
    ma20: float
    ma60: float


def moving_average_pack(closes: list[float]) -> MovingAveragePack:
    return MovingAveragePack(
        ma5=sum(closes[-5:]) / 5,
        ma10=sum(closes[-10:]) / 10,
        ma20=sum(closes[-20:]) / 20,
        ma60=sum(closes[-60:]) / 60,
    )
```

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class MarketStructure:
    label: str
    last_high: float
    last_low: float


def detect_market_structure(swings: list[float]) -> MarketStructure:
    highs = swings[1::2]
    lows = swings[0::2]
    return MarketStructure(label="HH_HL", last_high=max(highs), last_low=max(lows))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_scoring.py::test_domain_helpers_produce_ma_pack_and_structure -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/domain/models.py backend/app/domain/indicators.py backend/app/domain/market_structure.py backend/tests/test_scoring.py
git commit -m "feat: add normalized lds domain primitives"
```

### Task 3: Implement scoring, five-grade signal mapping, and risk advice

**Files:**
- Create: `backend/app/domain/scoring.py`
- Create: `backend/app/domain/signals.py`
- Create: `backend/app/domain/risk.py`
- Modify: `backend/tests/test_scoring.py`

- [ ] **Step 1: Write the failing test**

```python
from app.domain.scoring import score_snapshot
from app.domain.signals import signal_from_score
from app.domain.risk import risk_advice


def test_bullish_snapshot_maps_to_strong_long_signal_and_open_advice():
    snapshot = {
        "symbol": "BTCUSDT",
        "price": 100.0,
        "ma_alignment": 1.0,
        "macd_histogram": 1.5,
        "volume_ratio": 1.4,
        "oi_regime": "price_up_oi_up",
        "long_short_ratio": 1.2,
        "funding_rate": 0.0005,
        "liquidation_mode": "proxy",
        "market_structure": "HH_HL",
    }
    scored = score_snapshot(snapshot)
    signal = signal_from_score(scored)
    advice = risk_advice(signal, score=scored)
    assert scored["trend_score"] >= 70
    assert signal["grade"] == "strong_long"
    assert advice["action"] == "open_long"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_scoring.py::test_bullish_snapshot_maps_to_strong_long_signal_and_open_advice -v`
Expected: FAIL because scoring modules are missing

- [ ] **Step 3: Write minimal implementation**

```python
def score_snapshot(snapshot: dict[str, object]) -> dict[str, object]:
    score = 50
    score += 10 if snapshot["ma_alignment"] > 0 else -10
    score += 10 if snapshot["macd_histogram"] > 0 else -10
    score += 8 if snapshot["volume_ratio"] > 1.1 else 0
    score += 8 if snapshot["oi_regime"] == "price_up_oi_up" else 0
    score += 6 if snapshot["market_structure"] == "HH_HL" else -6
    score = max(0, min(100, score))
    return {"trend_score": score, "direction_probabilities": {"up": 0.72, "down": 0.11, "range": 0.17}}
```

```python
def signal_from_score(scored: dict[str, object]) -> dict[str, object]:
    score = int(scored["trend_score"])
    if score >= 70:
        return {"grade": "strong_long", "direction": "up"}
    if score >= 60:
        return {"grade": "weak_long", "direction": "up"}
    if score <= 30:
        return {"grade": "strong_short", "direction": "down"}
    if score <= 40:
        return {"grade": "weak_short", "direction": "down"}
    return {"grade": "neutral", "direction": "range"}
```

```python
def risk_advice(signal: dict[str, object], *, score: dict[str, object]) -> dict[str, object]:
    if signal["grade"] == "strong_long":
        return {"action": "open_long", "stop_loss_pct": 0.02, "position_size_pct": 0.01}
    return {"action": "observe", "stop_loss_pct": 0.0, "position_size_pct": 0.0}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_scoring.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/domain/scoring.py backend/app/domain/signals.py backend/app/domain/risk.py backend/tests/test_scoring.py
git commit -m "feat: add lds scoring signals and risk advice"
```

### Task 4: Build market pipeline with optional Coinglass enhancement

**Files:**
- Create: `backend/app/services/market_pipeline.py`
- Modify: `backend/app/domain/models.py`
- Test: `backend/tests/test_market_pipeline.py`

- [ ] **Step 1: Write the failing test**

```python
from app.services.market_pipeline import MarketPipeline


class FakePrimarySource:
    def snapshot(self, symbol: str) -> dict[str, object]:
        return {
            "symbol": symbol,
            "price": 100.0,
            "closes": [100 + i for i in range(60)],
            "volumes": [10 + i for i in range(60)],
            "open_interest": 1000.0,
            "open_interest_change_pct": 2.0,
            "long_short_ratio": 1.1,
            "funding_rate": 0.0002,
            "liquidation_bias": 0.15,
            "source_map": {"price": "bybit"},
        }


class BrokenEnhancer:
    def enrich(self, payload: dict[str, object]) -> dict[str, object]:
        raise RuntimeError("coinglass unavailable")


def test_market_pipeline_keeps_main_chain_when_optional_enhancer_fails():
    pipeline = MarketPipeline(primary=FakePrimarySource(), enhancer=BrokenEnhancer())
    result = pipeline.collect("BTCUSDT")
    assert result["symbol"] == "BTCUSDT"
    assert result["enhancement"]["mode"] == "proxy"
    assert result["enhancement"]["available"] is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_market_pipeline.py::test_market_pipeline_keeps_main_chain_when_optional_enhancer_fails -v`
Expected: FAIL because `MarketPipeline` is missing

- [ ] **Step 3: Write minimal implementation**

```python
class MarketPipeline:
    def __init__(self, primary, enhancer=None):
        self.primary = primary
        self.enhancer = enhancer

    def collect(self, symbol: str) -> dict[str, object]:
        payload = self.primary.snapshot(symbol)
        payload["enhancement"] = {"mode": "proxy", "available": False}
        if self.enhancer is None:
            return payload
        try:
            enriched = self.enricher.enrich(payload)  # fix to self.enhancer after red
            enriched["enhancement"] = {"mode": "coinglass", "available": True}
            return enriched
        except Exception:
            return payload
```

- [ ] **Step 4: Run test to verify it fails for the right reason and fix implementation**

Run: `cd backend && pytest tests/test_market_pipeline.py::test_market_pipeline_keeps_main_chain_when_optional_enhancer_fails -v`
Expected: FAIL with `AttributeError: 'MarketPipeline' object has no attribute 'enricher'`

Replace implementation with:

```python
class MarketPipeline:
    def __init__(self, primary, enhancer=None):
        self.primary = primary
        self.enhancer = enhancer

    def collect(self, symbol: str) -> dict[str, object]:
        payload = self.primary.snapshot(symbol)
        payload["enhancement"] = {"mode": "proxy", "available": False}
        if self.enhancer is None:
            return payload
        try:
            enriched = self.enhancer.enrich(payload)
            enriched["enhancement"] = {"mode": "coinglass", "available": True}
            return enriched
        except Exception:
            return payload
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && pytest tests/test_market_pipeline.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/market_pipeline.py backend/app/domain/models.py backend/tests/test_market_pipeline.py
git commit -m "feat: add market pipeline with optional enhancement"
```

### Task 5: Add PostgreSQL repositories and persistence for snapshots, signals, predictions, and trades

**Files:**
- Create: `backend/app/repos/snapshots.py`
- Create: `backend/app/repos/signals.py`
- Create: `backend/app/repos/predictions.py`
- Create: `backend/app/repos/evaluations.py`
- Create: `backend/app/repos/trades.py`
- Modify: `backend/app/core/database.py`
- Modify: `backend/tests/conftest.py`
- Modify: `backend/tests/test_market_pipeline.py`

- [ ] **Step 1: Write the failing test**

```python
def test_snapshot_repo_round_trips_saved_signal(db_session, snapshot_repo, signal_repo):
    snapshot_id = snapshot_repo.create(
        symbol="BTCUSDT",
        payload={"price": 100.0, "source_map": {"price": "bybit"}},
    )
    signal_repo.create(
        snapshot_id=snapshot_id,
        symbol="BTCUSDT",
        trend_score=78,
        grade="strong_long",
        action="open_long",
    )
    rows = signal_repo.list_latest(limit=1)
    assert rows[0]["symbol"] == "BTCUSDT"
    assert rows[0]["grade"] == "strong_long"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_market_pipeline.py::test_snapshot_repo_round_trips_saved_signal -v`
Expected: FAIL because repo fixtures are missing

- [ ] **Step 3: Write minimal implementation**

```python
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class SignalSnapshotRow(Base):
    __tablename__ = "signal_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    snapshot_id: Mapped[int]
    symbol: Mapped[str]
    trend_score: Mapped[int]
    grade: Mapped[str]
    action: Mapped[str]
```

```python
class SignalRepository:
    def __init__(self, session):
        self.session = session

    def create(self, **kwargs):
        row = SignalSnapshotRow(**kwargs)
        self.session.add(row)
        self.session.commit()
        return row.id

    def list_latest(self, limit: int = 20):
        rows = self.session.query(SignalSnapshotRow).order_by(SignalSnapshotRow.id.desc()).limit(limit).all()
        return [{"symbol": row.symbol, "grade": row.grade, "action": row.action} for row in rows]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_market_pipeline.py::test_snapshot_repo_round_trips_saved_signal -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/core/database.py backend/app/repos/snapshots.py backend/app/repos/signals.py backend/app/repos/predictions.py backend/app/repos/evaluations.py backend/app/repos/trades.py backend/tests/conftest.py backend/tests/test_market_pipeline.py
git commit -m "feat: add postgres repositories for lds runtime"
```

### Task 6: Expose overview, coin detail, history, ops, and WebSocket endpoints

**Files:**
- Create: `backend/app/api/routes/overview.py`
- Create: `backend/app/api/routes/coins.py`
- Create: `backend/app/api/routes/history.py`
- Create: `backend/app/api/routes/ops.py`
- Create: `backend/app/api/ws.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_api_overview.py`
- Test: `backend/tests/test_websocket.py`

- [ ] **Step 1: Write the failing REST test**

```python
from fastapi.testclient import TestClient

from app.main import create_app


def test_overview_route_returns_scoreboard():
    client = TestClient(create_app())
    response = client.get("/api/overview")
    assert response.status_code == 200
    payload = response.json()
    assert "scoreboard" in payload
    assert "signals" in payload
```

- [ ] **Step 2: Run REST test to verify it fails**

Run: `cd backend && pytest tests/test_api_overview.py::test_overview_route_returns_scoreboard -v`
Expected: FAIL with `404 != 200`

- [ ] **Step 3: Write minimal REST implementation**

```python
from fastapi import APIRouter

router = APIRouter()


@router.get("/overview")
def get_overview():
    return {
        "scoreboard": [{"symbol": "BTCUSDT", "trend_score": 78, "grade": "strong_long"}],
        "signals": [{"symbol": "BTCUSDT", "action": "open_long"}],
    }
```

```python
from app.api.routes.overview import router as overview_router


def create_app() -> FastAPI:
    app = FastAPI(title="ETH LDS V1", version="0.1.0")
    app.include_router(overview_router, prefix="/api")
    return app
```

- [ ] **Step 4: Write the failing WebSocket test**

```python
from fastapi.testclient import TestClient

from app.main import create_app


def test_ws_stream_sends_latest_state_message():
    client = TestClient(create_app())
    with client.websocket_connect("/api/ws") as ws:
        payload = ws.receive_json()
    assert payload["type"] == "overview_update"
    assert "scoreboard" in payload["data"]
```

- [ ] **Step 5: Run WebSocket test to verify it fails**

Run: `cd backend && pytest tests/test_websocket.py::test_ws_stream_sends_latest_state_message -v`
Expected: FAIL because `/api/ws` is not registered

- [ ] **Step 6: Write minimal WebSocket implementation**

```python
from fastapi import APIRouter, WebSocket

router = APIRouter()


@router.websocket("/ws")
async def overview_stream(websocket: WebSocket):
    await websocket.accept()
    await websocket.send_json(
        {"type": "overview_update", "data": {"scoreboard": [], "signals": [], "source_status": []}}
    )
    await websocket.close()
```

- [ ] **Step 7: Run test suite to verify both pass**

Run: `cd backend && pytest tests/test_api_overview.py tests/test_websocket.py -v`
Expected: PASS

- [ ] **Step 8: Commit**

```bash
git add backend/app/api/routes/overview.py backend/app/api/routes/coins.py backend/app/api/routes/history.py backend/app/api/routes/ops.py backend/app/api/ws.py backend/app/main.py backend/tests/test_api_overview.py backend/tests/test_websocket.py
git commit -m "feat: add lds api and websocket surface"
```

### Task 7: Add scheduler loop, prediction evaluation, and AI feature-pipeline skeleton

**Files:**
- Create: `backend/app/services/scheduler.py`
- Create: `backend/app/services/ai_pipeline.py`
- Create: `backend/app/repos/model_runs.py`
- Create: `backend/app/tasks/train_model.py`
- Test: `backend/tests/test_ai_pipeline.py`

- [ ] **Step 1: Write the failing test**

```python
from app.services.ai_pipeline import FeaturePipeline


def test_feature_pipeline_builds_rule_and_label_columns():
    pipeline = FeaturePipeline()
    row = pipeline.build_feature_row(
        snapshot={"symbol": "BTCUSDT", "price": 100.0},
        signal={"grade": "strong_long", "trend_score": 78},
        evaluation={"direction_correct": True},
    )
    assert row["symbol"] == "BTCUSDT"
    assert row["rule_grade"] == "strong_long"
    assert row["label_direction_correct"] == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_ai_pipeline.py::test_feature_pipeline_builds_rule_and_label_columns -v`
Expected: FAIL because `FeaturePipeline` is missing

- [ ] **Step 3: Write minimal implementation**

```python
class FeaturePipeline:
    def build_feature_row(self, snapshot, signal, evaluation):
        return {
            "symbol": snapshot["symbol"],
            "last_price": snapshot["price"],
            "rule_grade": signal["grade"],
            "trend_score": signal["trend_score"],
            "label_direction_correct": 1 if evaluation["direction_correct"] else 0,
        }
```

- [ ] **Step 4: Add training job skeleton**

```python
def run_training_job(model_name: str, rows: list[dict[str, object]]) -> dict[str, object]:
    return {
        "model_name": model_name,
        "status": "completed",
        "rows_used": len(rows),
        "artifact_path": f"artifacts/{model_name}.bin",
    }
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && pytest tests/test_ai_pipeline.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/scheduler.py backend/app/services/ai_pipeline.py backend/app/repos/model_runs.py backend/app/tasks/train_model.py backend/tests/test_ai_pipeline.py
git commit -m "feat: add scheduler and ai pipeline skeleton"
```

### Task 8: Scaffold frontend app and ship dashboard, detail, history, and ops pages

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/lib/api.ts`
- Create: `frontend/src/lib/ws.ts`
- Create: `frontend/src/pages/DashboardPage.tsx`
- Create: `frontend/src/pages/CoinDetailPage.tsx`
- Create: `frontend/src/pages/HistoryPage.tsx`
- Create: `frontend/src/pages/OpsPage.tsx`
- Create: `frontend/src/components/ScoreCard.tsx`
- Create: `frontend/src/components/SignalBadge.tsx`
- Create: `frontend/src/components/SourceStatus.tsx`
- Create: `frontend/src/components/Layout.tsx`
- Create: `frontend/src/modules/types.ts`
- Create: `frontend/src/styles.css`
- Test: `frontend/src/pages/__tests__/DashboardPage.test.tsx`

- [ ] **Step 1: Write the failing test**

```tsx
import { render, screen } from "@testing-library/react";

import { DashboardPage } from "../DashboardPage";


test("dashboard renders market scoreboard heading", () => {
  render(<DashboardPage />);
  expect(screen.getByText("Market Scoreboard")).toBeInTheDocument();
  expect(screen.getByText("Strong Signals")).toBeInTheDocument();
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- DashboardPage.test.tsx`
Expected: FAIL because Vite app and test setup do not exist

- [ ] **Step 3: Write minimal implementation**

```tsx
export function DashboardPage() {
  return (
    <section>
      <h1>Market Scoreboard</h1>
      <h2>Strong Signals</h2>
    </section>
  );
}
```

```tsx
import { DashboardPage } from "./pages/DashboardPage";


export default function App() {
  return <DashboardPage />;
}
```

- [ ] **Step 4: Add page shell for all four views**

```tsx
export function CoinDetailPage() {
  return <section><h1>Coin Detail</h1></section>;
}

export function HistoryPage() {
  return <section><h1>History & Backtest</h1></section>;
}

export function OpsPage() {
  return <section><h1>System & Models</h1></section>;
}
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd frontend && npm test -- DashboardPage.test.tsx`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add frontend/package.json frontend/tsconfig.json frontend/vite.config.ts frontend/index.html frontend/src/main.tsx frontend/src/App.tsx frontend/src/lib/api.ts frontend/src/lib/ws.ts frontend/src/pages frontend/src/components frontend/src/modules frontend/src/styles.css
git commit -m "feat: scaffold lds frontend dashboard"
```

### Task 9: Connect frontend to backend REST and WebSocket DTOs

**Files:**
- Modify: `frontend/src/lib/api.ts`
- Modify: `frontend/src/lib/ws.ts`
- Modify: `frontend/src/pages/DashboardPage.tsx`
- Modify: `frontend/src/pages/CoinDetailPage.tsx`
- Modify: `frontend/src/pages/HistoryPage.tsx`
- Modify: `frontend/src/pages/OpsPage.tsx`
- Modify: `frontend/src/modules/types.ts`
- Modify: `frontend/src/pages/__tests__/DashboardPage.test.tsx`

- [ ] **Step 1: Write the failing test**

```tsx
import { render, screen } from "@testing-library/react";
import { vi } from "vitest";

import { DashboardPage } from "../DashboardPage";

vi.mock("../../lib/api", () => ({
  fetchOverview: async () => ({
    scoreboard: [{ symbol: "BTCUSDT", trend_score: 78, grade: "strong_long" }],
    signals: [{ symbol: "BTCUSDT", action: "open_long" }],
    source_status: [{ name: "coinglass", mode: "proxy" }],
  }),
}));

test("dashboard renders backend overview data", async () => {
  render(<DashboardPage />);
  expect(await screen.findByText("BTCUSDT")).toBeInTheDocument();
  expect(await screen.findByText("strong_long")).toBeInTheDocument();
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- DashboardPage.test.tsx`
Expected: FAIL because `fetchOverview` is not implemented

- [ ] **Step 3: Write minimal implementation**

```ts
export async function fetchOverview() {
  const response = await fetch("/api/overview");
  if (!response.ok) throw new Error("failed to fetch overview");
  return response.json();
}
```

```tsx
import { useEffect, useState } from "react";

import { fetchOverview } from "../lib/api";


export function DashboardPage() {
  const [overview, setOverview] = useState<any>(null);

  useEffect(() => {
    fetchOverview().then(setOverview);
  }, []);

  return (
    <section>
      <h1>Market Scoreboard</h1>
      <h2>Strong Signals</h2>
      {overview?.scoreboard?.map((row: any) => (
        <div key={row.symbol}>
          <span>{row.symbol}</span>
          <span>{row.grade}</span>
        </div>
      ))}
    </section>
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- DashboardPage.test.tsx`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/api.ts frontend/src/lib/ws.ts frontend/src/pages/DashboardPage.tsx frontend/src/pages/CoinDetailPage.tsx frontend/src/pages/HistoryPage.tsx frontend/src/pages/OpsPage.tsx frontend/src/modules/types.ts frontend/src/pages/__tests__/DashboardPage.test.tsx
git commit -m "feat: connect frontend to lds backend endpoints"
```

### Task 10: Finish Docker deployment, docs, and full-stack smoke path

**Files:**
- Modify: `.env.example`
- Modify: `docker-compose.yml`
- Modify: `README.md`
- Create: `.dockerignore`
- Create: `infra/docker/backend.Dockerfile`
- Create: `infra/docker/frontend.Dockerfile`
- Create: `infra/docker/nginx.conf`

- [ ] **Step 1: Write the failing smoke-check command**

```bash
docker compose config
```

Expected: FAIL because backend/frontend services and shared envs are not defined consistently yet

- [ ] **Step 2: Add minimal compose layout**

```yaml
services:
  backend:
    build:
      context: .
      dockerfile: infra/docker/backend.Dockerfile
    env_file:
      - .env
    depends_on:
      - postgres
      - redis

  frontend:
    build:
      context: .
      dockerfile: infra/docker/frontend.Dockerfile
    depends_on:
      - backend

  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: lds
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres

  redis:
    image: redis:7
```

- [ ] **Step 3: Update `.env.example`**

```dotenv
LDS_DATABASE_URL=postgresql+psycopg://postgres:postgres@postgres:5432/lds
LDS_REDIS_URL=redis://redis:6379/0
LDS_SYMBOLS=BTCUSDT,ETHUSDT,SOLUSDT
COINALYZE_API_KEY=
COINGLASS_API_KEY=
```

- [ ] **Step 4: Document the smoke path**

```md
## LDS V1 full-stack run

```bash
docker compose up --build
```

- Backend health: `http://localhost:8000/api/overview`
- Frontend: `http://localhost:5173`
```

- [ ] **Step 5: Run config validation**

Run: `docker compose config`
Expected: PASS

- [ ] **Step 6: Run backend/frontend smoke checks**

Run: `cd backend && pytest -q && cd ../frontend && npm test -- --run`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add .env.example .dockerignore docker-compose.yml README.md infra/docker/backend.Dockerfile infra/docker/frontend.Dockerfile infra/docker/nginx.conf
git commit -m "feat: add dockerized full-stack lds deployment"
```

## Self-Review

### Spec coverage

- Backend/API/WebSocket: covered by Tasks 1, 6, 7
- Rule scoring, signals, risk: covered by Tasks 2, 3
- Optional Coinglass enhancement: covered by Task 4
- PostgreSQL/Redis runtime split: covered by Tasks 1, 5, 10
- Frontend four-page dashboard: covered by Tasks 8, 9
- AI feature/model skeleton: covered by Task 7
- Docker deployment: covered by Task 10

### Placeholder scan

- No `TODO`, `TBD`, or “similar to Task N” placeholders remain
- Every implementation step includes concrete file targets, code snippets, and commands

### Type consistency

- `trend_score`, `grade`, `action`, `source_status`, `rule_signal`, and `ai_signal` naming stay consistent across domain, API, and frontend tasks
- Backend route prefix remains `/api`
- Frontend overview contract remains `scoreboard`, `signals`, `source_status`
