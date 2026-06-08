# Coinglass Monitor Design

## Goal

Build a container-friendly crypto market monitor that runs every 5 minutes, analyzes `BTC`, `ETH`, and `SOL`, pushes concise reports to DingTalk, stores all runs locally, evaluates prior predictions after `1h` and `2h` with `2h` as the main score, runs a guarded paper-trading simulator, and uses historical outcomes to produce human-reviewed strategy-tuning suggestions.

## Scope

### In scope

- `BTC`, `ETH`, `SOL`
- 5-minute analysis cadence
- Output grouped by coin
- Indicators and market context:
  - current price
  - liquidation map or liquidation-pressure proxy
  - open interest
  - long/short ratio
  - `15m MACD`
  - `15m MA20`
  - `15m BOLL`
  - volume
- Predictions for `1h`, `2h`, `4h`
- Local persistence of snapshots, predictions, evaluations, and simulated trades
- DingTalk summary push every 5 minutes plus higher-confidence alerts
- `1h` and `2h` evaluation, with `2h` as primary
- Paper trading:
  - margin = `1%` of equity
  - leverage = `100x`
  - stop loss = `2%`
  - only open when signal quality gates pass
  - same coin: no stacking, but can close and reverse on validated opposite signal
- Strategy learner:
  - uses history as baseline
  - LLM writes candidate tuning suggestions
  - human approval required before any config change

### Out of scope for first implementation

- Fully automatic strategy self-modification
- Exchange-specific exact liquidation-price formulas
- Production HA deployment
- Multi-user dashboards

## Constraints

- Start with the principle of **not upgrading Coinglass**
- The system must still work when Coinglass data is partial or unavailable
- The first delivery must be easy to migrate to a server
- Docker must be a first-class execution path

## Architecture

The system is a single Python service with clear internal modules and one scheduler loop. It is designed to run locally or inside Docker with no code changes between environments.

Core modules:

1. `scheduler`
   - triggers a full run every 5 minutes
   - scans for predictions that now need `1h` or `2h` evaluation

2. `collectors`
   - talks to data providers
   - normalizes responses into a provider-agnostic shape

3. `indicators`
   - computes derived technical indicators from OHLCV when not provided directly

4. `predictor`
   - rule-based scoring engine
   - outputs structured `1h`, `2h`, `4h` forecasts and probabilities

5. `narrator`
   - produces Chinese report text from structured prediction results
   - does not own scoring logic

6. `paper_trader`
   - guarded trade-entry simulator driven by `2h` predictions

7. `strategy_learner`
   - reads historical outcomes
   - produces candidate tuning suggestions for human review

8. `storage`
   - persists structured records to SQLite
   - stores full run payloads as JSON snapshots

9. `notifier`
   - sends DingTalk summary and alert messages

## Data-source design

The data layer is intentionally split into primary and fallback sources so the system can validate the workflow without a Coinglass plan upgrade.

### Field matrix

| Field | Primary source | Fallback source | Notes |
| --- | --- | --- | --- |
| Current price | Bybit ticker / latest kline close | Bitget ticker / kline close | No paid dependency required |
| OHLCV for `15m` indicators | Bybit `15m` kline | Bitget `15m` kline | Used to compute `MACD`, `MA20`, `BOLL` locally |
| Volume | Bybit OHLCV volume | Bitget OHLCV volume | First version uses exchange-specific volume |
| Open interest | Bybit public OI | Bitget public OI | Coinglass can enhance later |
| Long/short ratio | Bybit public long-short ratio | Bitget public long-short ratio | Use exchange-level ratio when Coinglass is absent |
| Liquidation signal | Coinglass liquidation map / heatmap if available | Bybit or Bitget liquidation stream summary | Fallback is a proxy, not a full heatmap |
| Cross-exchange aggregation | Coinglass if available | none | When absent, result is explicitly marked as single-exchange view |

### Online research conclusions

Based on the official docs reviewed on `2026-06-07`:

- Coinglass can provide direct market and indicator endpoints, but low subscription tiers limit `15m` and below.
- Bybit public APIs can cover:
  - `kline`
  - `open interest`
  - `long/short ratio`
  - liquidation stream
- Bitget public APIs can cover:
  - `kline`
  - `open interest`
  - `long/short ratio`
  - ticker
  - liquidation stream
- No exchange fallback fully replaces Coinglass liquidation heatmaps or cross-exchange aggregation. Fallback mode must label those outputs as proxies.

### First implementation policy

The first implementation should work with:

- no Coinglass key at all
- optional Coinglass key when available
- Bybit as the default primary runtime source
- Bitget as a secondary fallback source

This satisfies the user's request to validate effect first without upgrading Coinglass.

## Prediction model

The prediction engine is a rule-based weighted scorer. LLM is used only for explanation and tuning suggestions.

### Inputs

- trend indicators from `15m` OHLCV
- OI trend
- long/short ratio regime
- liquidation-pressure proxy
- volume regime

### Outputs per coin

- current summary
- `1h`, `2h`, `4h` forecast objects
- per-horizon direction probabilities:
  - `up`
  - `down`
  - `range`
- target prices:
  - bullish target
  - bearish target
  - range bounds
- support and resistance levels
- score breakdown by factor
- confidence label

### Probability policy

Probabilities come from normalized rule scores. They must remain structured and machine-readable so later evaluation can test calibration quality.

## Evaluation model

Each prediction is re-checked at `1h` and `2h`.

### Evaluation dimensions

- direction correctness
- target reach
- probability calibration
- max favorable excursion
- max adverse excursion

### Primary metric

`2h` evaluation is the main score used for:

- report feedback
- paper-trader usefulness checks
- strategy-learning suggestions

## Paper trader

The paper trader does not force a trade on every run.

### Entry gates

All conditions must pass:

- `2h` direction probability above threshold
- multi-factor confluence threshold passed
- reward/risk threshold passed against `2%` stop loss
- no duplicate active position on the same coin and side

### Position model

- margin = `1%` of current equity
- leverage = `100x`
- long when bullish signal is approved
- short when bearish signal is approved

### Exit model

- stop loss at `2%`
- take profit at predicted target
- reverse if an opposite signal passes all entry gates
- record `1h` state
- record `2h` state
- record estimated liquidation event if crossed

### Important note

The first version uses a conservative estimated liquidation threshold rather than exchange-perfect margin rules. This keeps the simulator deterministic and easy to compare across sources.

## Strategy learner

The learner is controlled, not autonomous.

### Responsibilities

- summarize prediction and trade history
- ask an LLM for candidate parameter changes
- write candidate config files and comparison notes

### Safety boundary

- the learner cannot directly change the active strategy
- every candidate must be human-approved
- later versions may add offline replay comparison before approval

## Persistence model

SQLite tables:

- `analysis_runs`
- `coin_snapshots`
- `predictions`
- `evaluations`
- `paper_trades`
- `strategy_candidates`

JSON snapshots:

- one JSON file per run with all normalized inputs and outputs

This split keeps the system easy to inspect manually while still allowing filtered queries and reports.

## Reporting

### DingTalk standard message

Every 5 minutes:

- grouped by `BTC`, `ETH`, `SOL`
- current price
- indicator summary
- `1h`, `2h`, `4h` direction probabilities
- key target levels
- short explanation
- any newly-completed `2h` evaluation summary

### DingTalk high-priority alert

Send an extra alert only when:

- `2h` confidence is high enough
- or price is near a predicted key level

## Error handling and degradation

- missing fields reduce factor weights instead of aborting the run
- one coin failure must not block other coins
- notifier failure must not lose local storage
- data-source origin must be included in stored records and reports
- when liquidation map is unavailable, the report must explicitly say a liquidation proxy is being used

## Deployment

The first implementation should ship with:

- `Dockerfile`
- `docker-compose.yml`
- `.env.example`
- local persistent mount for `data/`

Migration to a server should require only:

- copying the project
- filling environment variables
- mounting persistent storage
- starting Docker Compose
