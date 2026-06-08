# Coinglass Monitor MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Docker-friendly Python MVP that can collect fallback market data for `BTC`, `ETH`, and `SOL`, compute indicators, generate predictions, evaluate historical predictions, simulate guarded trades, persist local history, and format DingTalk messages.

**Architecture:** A single Python service runs one analysis cycle at a time. Bybit is the default data source, Bitget is the fallback, optional Coinglass enriches liquidation context, SQLite stores structured history, and JSON snapshots preserve full run context for debugging and strategy review.

**Tech Stack:** Python 3.12, pytest, SQLite, Docker, Docker Compose

---

### Task 1: Project skeleton and configuration

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `Dockerfile`
- Create: `docker-compose.yml`
- Create: `src/coinglass_monitor/__init__.py`
- Create: `src/coinglass_monitor/config.py`
- Create: `src/coinglass_monitor/cli.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write the failing test**

```python
from coinglass_monitor.config import AppConfig


def test_default_symbols_are_loaded():
    cfg = AppConfig.from_mapping({})
    assert cfg.symbols == ("BTCUSDT", "ETHUSDT", "SOLUSDT")
    assert cfg.base_currency == "USDT"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError` or missing `AppConfig`

- [ ] **Step 3: Write minimal implementation**

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class AppConfig:
    symbols: tuple[str, ...]
    base_currency: str

    @classmethod
    def from_mapping(cls, values: dict[str, str]) -> "AppConfig":
        symbols = tuple(values.get("SYMBOLS", "BTCUSDT,ETHUSDT,SOLUSDT").split(","))
        return cls(symbols=symbols, base_currency=values.get("BASE_CURRENCY", "USDT"))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_config.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml .env.example Dockerfile docker-compose.yml src/coinglass_monitor/__init__.py src/coinglass_monitor/config.py src/coinglass_monitor/cli.py tests/test_config.py
git commit -m "feat: scaffold coinglass monitor mvp"
```

### Task 2: Indicator calculations

**Files:**
- Create: `src/coinglass_monitor/indicators.py`
- Test: `tests/test_indicators.py`

- [ ] **Step 1: Write the failing test**

```python
from coinglass_monitor.indicators import sma, bollinger_bands


def test_bollinger_bands_use_last_20_closes():
    closes = [float(i) for i in range(1, 31)]
    mid, upper, lower = bollinger_bands(closes, window=20, multiplier=2.0)
    assert round(mid, 2) == 20.5
    assert upper > mid
    assert lower < mid
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_indicators.py -v`
Expected: FAIL because `bollinger_bands` is missing

- [ ] **Step 3: Write minimal implementation**

```python
def sma(values, window):
    ...


def bollinger_bands(values, window, multiplier):
    ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_indicators.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/coinglass_monitor/indicators.py tests/test_indicators.py
git commit -m "feat: add indicator calculations"
```

### Task 3: Data models and provider fallback

**Files:**
- Create: `src/coinglass_monitor/models.py`
- Create: `src/coinglass_monitor/providers/base.py`
- Create: `src/coinglass_monitor/providers/bybit.py`
- Create: `src/coinglass_monitor/providers/bitget.py`
- Create: `src/coinglass_monitor/providers/composite.py`
- Test: `tests/test_providers.py`

- [ ] **Step 1: Write the failing test**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_providers.py -v`
Expected: FAIL because `CompositeProvider` is missing

- [ ] **Step 3: Write minimal implementation**

```python
class CompositeProvider:
    def __init__(self, providers):
        self.providers = providers

    def fetch_coin_state(self, symbol):
        ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_providers.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/coinglass_monitor/models.py src/coinglass_monitor/providers tests/test_providers.py
git commit -m "feat: add fallback market data providers"
```

### Task 4: Prediction engine

**Files:**
- Create: `src/coinglass_monitor/predictor.py`
- Test: `tests/test_predictor.py`

- [ ] **Step 1: Write the failing test**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_predictor.py -v`
Expected: FAIL because `build_prediction` is missing

- [ ] **Step 3: Write minimal implementation**

```python
def build_prediction(snapshot):
    ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_predictor.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/coinglass_monitor/predictor.py tests/test_predictor.py
git commit -m "feat: add rule-based prediction engine"
```

### Task 5: Storage and evaluation

**Files:**
- Create: `src/coinglass_monitor/storage.py`
- Create: `src/coinglass_monitor/evaluator.py`
- Test: `tests/test_storage_and_evaluator.py`

- [ ] **Step 1: Write the failing test**

```python
from pathlib import Path

from coinglass_monitor.evaluator import evaluate_prediction
from coinglass_monitor.storage import Storage


def test_evaluation_marks_correct_direction_and_target():
    result = evaluate_prediction(
        prediction={
            "symbol": "BTCUSDT",
            "entry_price": 100.0,
            "horizon": "2h",
            "direction": "up",
            "target_price": 105.0,
            "probabilities": {"up": 0.7, "down": 0.2, "range": 0.1},
        },
        observed_prices=[100.0, 101.0, 103.0, 105.2],
    )
    assert result["direction_correct"] is True
    assert result["target_hit"] is True
    assert result["probability_grade"] == "well_calibrated"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_storage_and_evaluator.py -v`
Expected: FAIL because `evaluate_prediction` is missing

- [ ] **Step 3: Write minimal implementation**

```python
def evaluate_prediction(prediction, observed_prices):
    ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_storage_and_evaluator.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/coinglass_monitor/storage.py src/coinglass_monitor/evaluator.py tests/test_storage_and_evaluator.py
git commit -m "feat: add persistence and evaluation"
```

### Task 6: Paper trader

**Files:**
- Create: `src/coinglass_monitor/paper_trader.py`
- Test: `tests/test_paper_trader.py`

- [ ] **Step 1: Write the failing test**

```python
from coinglass_monitor.paper_trader import maybe_open_trade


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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_paper_trader.py -v`
Expected: FAIL because `maybe_open_trade` is missing

- [ ] **Step 3: Write minimal implementation**

```python
def maybe_open_trade(equity, symbol, price, prediction):
    ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_paper_trader.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/coinglass_monitor/paper_trader.py tests/test_paper_trader.py
git commit -m "feat: add guarded paper trader"
```

### Task 7: Narration and DingTalk message formatting

**Files:**
- Create: `src/coinglass_monitor/narrator.py`
- Create: `src/coinglass_monitor/notifier.py`
- Test: `tests/test_notifier.py`

- [ ] **Step 1: Write the failing test**

```python
from coinglass_monitor.notifier import build_dingtalk_message


def test_dingtalk_message_groups_output_by_coin():
    message = build_dingtalk_message(
        runs=[
            {
                "symbol": "BTCUSDT",
                "price": 100.0,
                "summary": "偏多",
                "prediction": {"2h": {"direction": "up", "probabilities": {"up": 0.71}}},
            }
        ],
        evaluations=[],
    )
    assert "BTCUSDT" in message
    assert "2h" in message
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_notifier.py -v`
Expected: FAIL because `build_dingtalk_message` is missing

- [ ] **Step 3: Write minimal implementation**

```python
def build_dingtalk_message(runs, evaluations):
    ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_notifier.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/coinglass_monitor/narrator.py src/coinglass_monitor/notifier.py tests/test_notifier.py
git commit -m "feat: add dingtalk formatting"
```

### Task 8: Orchestration and CLI run-once flow

**Files:**
- Create: `src/coinglass_monitor/service.py`
- Modify: `src/coinglass_monitor/cli.py`
- Test: `tests/test_service.py`

- [ ] **Step 1: Write the failing test**

```python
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


def test_service_run_once_returns_three_coin_results(tmp_path):
    service = AnalysisService(data_dir=tmp_path, provider=FakeProvider(), notifier=None)
    result = service.run_once()
    assert len(result["coins"]) == 3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_service.py -v`
Expected: FAIL because `AnalysisService` is missing

- [ ] **Step 3: Write minimal implementation**

```python
class AnalysisService:
    def run_once(self):
        ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_service.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/coinglass_monitor/service.py src/coinglass_monitor/cli.py tests/test_service.py
git commit -m "feat: add run-once analysis workflow"
```

### Task 9: Strategy learner

**Files:**
- Create: `src/coinglass_monitor/strategy_learner.py`
- Test: `tests/test_strategy_learner.py`

- [ ] **Step 1: Write the failing test**

```python
from coinglass_monitor.strategy_learner import summarize_history


def test_strategy_summary_flags_repeated_overconfidence():
    summary = summarize_history(
        [
            {"symbol": "BTCUSDT", "direction_correct": False, "predicted_up_probability": 0.8},
            {"symbol": "BTCUSDT", "direction_correct": False, "predicted_up_probability": 0.75},
        ]
    )
    assert summary["overconfidence_flags"] == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_strategy_learner.py -v`
Expected: FAIL because `summarize_history` is missing

- [ ] **Step 3: Write minimal implementation**

```python
def summarize_history(rows):
    ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_strategy_learner.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/coinglass_monitor/strategy_learner.py tests/test_strategy_learner.py
git commit -m "feat: add strategy learning summaries"
```

### Task 10: Full verification

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Write run instructions**

```markdown
# Coinglass Monitor MVP

## Run tests

`pytest -q`

## Run once

`python -m coinglass_monitor.cli run-once`
```

- [ ] **Step 2: Run the full test suite**

Run: `pytest -q`
Expected: all tests pass

- [ ] **Step 3: Run the service once locally**

Run: `PYTHONPATH=src python -m coinglass_monitor.cli run-once --dry-run`
Expected: exits `0` and prints grouped coin output

- [ ] **Step 4: Build the Docker image**

Run: `docker build -t coinglass-monitor-mvp .`
Expected: exits `0`

- [ ] **Step 5: Commit**

```bash
git add README.md
git commit -m "docs: add mvp usage guide"
```
