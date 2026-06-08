from __future__ import annotations

from datetime import UTC, datetime, timedelta
import logging

from coinglass_monitor.providers.http import get_json


logger = logging.getLogger(__name__)


def _strip_symbol(symbol: str) -> str:
    for suffix in ("USDT", "USD", "PERP"):
        if symbol.endswith(suffix):
            return symbol[: -len(suffix)]
    return symbol


class CoinalyzeClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.coinalyze.net/v1",
        *,
        retries: int = 3,
        retry_delay: float = 0.5,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.retries = retries
        self.retry_delay = retry_delay

    def _request(self, path: str, params: dict[str, object] | None = None) -> list[dict[str, object]]:
        merged = dict(params or {})
        merged["api_key"] = self.api_key
        return get_json(
            f"{self.base_url}{path}",
            params=merged,
            retries=self.retries,
            retry_delay=self.retry_delay,
        )

    def get_future_markets(self) -> list[dict[str, object]]:
        payload = self._request("/future-markets")
        return payload if isinstance(payload, list) else []

    def get_open_interest_history(self, symbols: list[str], interval: str = "15min", limit: int = 2, convert_to_usd: bool = True):
        return self._history_request(
            "/open-interest-history",
            symbols=symbols,
            interval=interval,
            limit=limit,
            extra={"convert_to_usd": str(convert_to_usd).lower()},
        )

    def get_funding_rate_history(self, symbols: list[str], interval: str = "15min", limit: int = 1):
        return self._history_request("/funding-rate-history", symbols=symbols, interval=interval, limit=limit)

    def get_long_short_ratio_history(self, symbols: list[str], interval: str = "15min", limit: int = 1):
        return self._history_request("/long-short-ratio-history", symbols=symbols, interval=interval, limit=limit)

    def get_liquidation_history(self, symbols: list[str], interval: str = "15min", limit: int = 4):
        return self._history_request(
            "/liquidation-history",
            symbols=symbols,
            interval=interval,
            limit=limit,
            extra={"convert_to_usd": "true"},
        )

    def _history_request(self, path: str, *, symbols: list[str], interval: str, limit: int, extra: dict[str, object] | None = None):
        now = datetime.now(UTC)
        spacing = {
            "1min": timedelta(minutes=1),
            "5min": timedelta(minutes=5),
            "15min": timedelta(minutes=15),
            "30min": timedelta(minutes=30),
            "1hour": timedelta(hours=1),
            "2hour": timedelta(hours=2),
            "4hour": timedelta(hours=4),
            "6hour": timedelta(hours=6),
            "12hour": timedelta(hours=12),
            "daily": timedelta(days=1),
        }[interval]
        from_dt = now - (spacing * max(limit, 2))
        payload = self._request(
            path,
            params={
                "symbols": ",".join(symbols),
                "interval": interval,
                "from": int(from_dt.timestamp()),
                "to": int(now.timestamp()),
                **(extra or {}),
            },
        )
        indexed: dict[str, list[dict[str, object]]] = {}
        for row in payload if isinstance(payload, list) else []:
            indexed[str(row.get("symbol", "")).upper()] = row.get("history", [])
        return indexed


class CoinalyzeEnricher:
    def __init__(
        self,
        client: CoinalyzeClient,
        exchange_preferences: tuple[str, ...] = ("binance", "bybit", "okx", "bitget"),
        market_symbol_overrides: dict[str, str] | None = None,
    ):
        self.client = client
        self.exchange_preferences = tuple(exchange.lower() for exchange in exchange_preferences)
        self._market_map: dict[str, str] | None = market_symbol_overrides

    def _market_symbol(self, symbol: str) -> str | None:
        if self._market_map is None:
            self._market_map = self._build_market_map()
        return self._market_map.get(symbol)

    def _build_market_map(self) -> dict[str, str]:
        rows = self.client.get_future_markets()
        grouped: dict[str, list[dict[str, object]]] = {}
        for row in rows:
            base_asset = str(row.get("base_asset", "")).upper()
            quote_asset = str(row.get("quote_asset", "")).upper()
            if not base_asset or quote_asset != "USDT":
                continue
            key = f"{base_asset}USDT"
            grouped.setdefault(key, []).append(row)

        selected: dict[str, str] = {}
        for key, candidates in grouped.items():
            chosen_symbol = None
            best_rank = len(self.exchange_preferences) + 1
            for row in candidates:
                if not row.get("is_perpetual", False):
                    continue
                exchange = str(row.get("exchange", "")).lower()
                try:
                    rank = self.exchange_preferences.index(exchange)
                except ValueError:
                    rank = len(self.exchange_preferences)
                if rank < best_rank:
                    chosen_symbol = str(row.get("symbol", "")).upper()
                    best_rank = rank
            if chosen_symbol:
                selected[key] = chosen_symbol
        return selected

    def enrich(self, snapshot: dict[str, object]) -> dict[str, object]:
        enriched = dict(snapshot)
        metadata = dict(enriched.get("metadata", {}))
        base_symbol = str(snapshot["symbol"]).upper()
        market_symbol = self._market_symbol(base_symbol)
        if not market_symbol:
            metadata["coinalyze_error"] = f"no market mapping for {base_symbol}"
            enriched["metadata"] = metadata
            return enriched
        try:
            oi_rows = self.client.get_open_interest_history([market_symbol], interval="15min", limit=2, convert_to_usd=True).get(market_symbol, [])
            if oi_rows:
                current_oi = _row_value(oi_rows[0])
                previous_oi = _row_value(oi_rows[1], default=current_oi) if len(oi_rows) > 1 else current_oi
                enriched["open_interest"] = current_oi
                if previous_oi:
                    enriched["open_interest_change_pct"] = ((current_oi - previous_oi) / previous_oi) * 100

            funding_rows = self.client.get_funding_rate_history([market_symbol], interval="15min", limit=1).get(market_symbol, [])
            if funding_rows:
                enriched["funding_rate"] = _row_value(funding_rows[0])

            lsr_rows = self.client.get_long_short_ratio_history([market_symbol], interval="15min", limit=1).get(market_symbol, [])
            if lsr_rows:
                enriched["long_short_ratio"] = _row_value(lsr_rows[0], keys=("r", "value"), default=enriched["long_short_ratio"])

            liquidation_rows = self.client.get_liquidation_history([market_symbol], interval="15min", limit=4).get(market_symbol, [])
            long_total = sum(float(row.get("l", 0.0)) for row in liquidation_rows)
            short_total = sum(float(row.get("s", 0.0)) for row in liquidation_rows)
            total = long_total + short_total
            if total > 0:
                enriched["liquidation_bias"] = (long_total - short_total) / total

            metadata["market_enrichment_source"] = "coinalyze"
            metadata["coinalyze_market_symbol"] = market_symbol
            metadata["coinalyze_liquidation_totals"] = {"long_usd": long_total, "short_usd": short_total}
        except Exception as exc:  # noqa: BLE001
            logger.warning("Coinalyze enrichment failed for %s via %s: %s", base_symbol, market_symbol, exc)
            metadata["coinalyze_error"] = str(exc)
        enriched["metadata"] = metadata
        return enriched


def _row_value(row: dict[str, object], keys: tuple[str, ...] = ("c", "value"), default: float = 0.0) -> float:
    for key in keys:
        value = row.get(key)
        if value is not None:
            return float(value)
    return float(default)
