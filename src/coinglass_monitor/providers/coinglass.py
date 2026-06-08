from __future__ import annotations

import logging

from coinglass_monitor.providers.http import get_json


logger = logging.getLogger(__name__)


def _strip_symbol(symbol: str) -> str:
    for suffix in ("USDT", "USD", "PERP"):
        if symbol.endswith(suffix):
            return symbol[: -len(suffix)]
    return symbol


class CoinglassClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://open-api-v4.coinglass.com",
        *,
        retries: int = 3,
        retry_delay: float = 0.5,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.retries = retries
        self.retry_delay = retry_delay

    def _headers(self) -> dict[str, str]:
        return {"accept": "application/json", "CG-API-KEY": self.api_key}

    def _request(self, path: str, params: dict[str, object] | None = None) -> dict[str, object]:
        return get_json(
            f"{self.base_url}{path}",
            params=params,
            headers=self._headers(),
            retries=self.retries,
            retry_delay=self.retry_delay,
        )

    def get_subscription(self) -> dict[str, object]:
        payload = self._request("/api/user/account/subscription")
        return payload.get("data", {}) if isinstance(payload, dict) else {}

    def get_coins_markets(self) -> list[dict[str, object]]:
        payload = self._request("/api/futures/coins-markets")
        return payload.get("data", []) if isinstance(payload, dict) else []

    def get_liquidation_history(self, symbol: str, interval: str = "15m", limit: int = 4, exchange_list: str = "Binance,OKX,Bybit,Bitget") -> list[dict[str, object]]:
        payload = self._request(
            "/api/futures/liquidation/aggregated-history",
            params={"symbol": symbol, "interval": interval, "limit": limit, "exchange_list": exchange_list},
        )
        return payload.get("data", []) if isinstance(payload, dict) else []

    def get_liquidation_map(self, symbol: str, time_range: str = "1d") -> dict[str, object]:
        payload = self._request(
            "/api/futures/liquidation/aggregated-map",
            params={"symbol": symbol, "range": time_range},
        )
        return payload.get("data", {}) if isinstance(payload, dict) else {}


class CoinglassEnricher:
    def __init__(self, client: CoinglassClient, exchange_list: str = "Binance,OKX,Bybit,Bitget", liquidation_range: str = "1d"):
        self.client = client
        self.exchange_list = exchange_list
        self.liquidation_range = liquidation_range
        self._subscription: dict[str, object] | None = None
        self._coins_markets_by_symbol: dict[str, dict[str, object]] | None = None

    def _subscription_data(self) -> dict[str, object]:
        if self._subscription is None:
            self._subscription = self.client.get_subscription()
        return self._subscription

    def _coins_markets(self) -> dict[str, dict[str, object]]:
        if self._coins_markets_by_symbol is None:
            rows = self.client.get_coins_markets()
            self._coins_markets_by_symbol = {str(row.get("symbol", "")).upper(): row for row in rows}
        return self._coins_markets_by_symbol

    def enrich(self, snapshot: dict[str, object]) -> dict[str, object]:
        symbol = _strip_symbol(str(snapshot["symbol"]).upper())
        enriched = dict(snapshot)
        metadata = dict(enriched.get("metadata", {}))
        try:
            subscription = self._subscription_data()
            markets = self._coins_markets().get(symbol, {})
            if markets:
                enriched["open_interest"] = float(markets.get("open_interest_usd", enriched["open_interest"]))
                enriched["open_interest_change_pct"] = float(
                    markets.get("open_interest_change_percent_15m", enriched["open_interest_change_pct"])
                )
                metadata["coinglass_market"] = {
                    "price_change_percent_15m": markets.get("price_change_percent_15m"),
                    "volume_change_percent_1h": markets.get("volume_change_percent_1h"),
                    "volume_change_usd_1h": markets.get("volume_change_usd_1h"),
                }

            try:
                liquidation_rows = self.client.get_liquidation_history(
                    symbol=symbol,
                    interval="15m",
                    limit=4,
                    exchange_list=self.exchange_list,
                )
            except TypeError:
                liquidation_rows = self.client.get_liquidation_history(
                    symbol=symbol,
                    interval="15m",
                    limit=4,
                )
            long_total = sum(float(row.get("longLiquidationUsd", 0.0)) for row in liquidation_rows)
            short_total = sum(float(row.get("shortLiquidationUsd", 0.0)) for row in liquidation_rows)
            total = long_total + short_total
            if total > 0:
                enriched["liquidation_bias"] = (long_total - short_total) / total
            liquidation_map = self.client.get_liquidation_map(symbol=symbol, time_range=self.liquidation_range)
            metadata["coinglass_plan"] = subscription.get("plan") or subscription.get("name") or "unknown"
            metadata["liquidation_map_available"] = bool(liquidation_map)
            metadata["liquidation_map_summary"] = _summarize_liquidation_map(liquidation_map)
            metadata["liquidation_history_totals"] = {
                "long_usd": long_total,
                "short_usd": short_total,
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("Coinglass enrichment failed for %s: %s", symbol, exc)
            metadata["coinglass_error"] = str(exc)
        enriched["metadata"] = metadata
        return enriched


def _summarize_liquidation_map(liquidation_map: dict[str, object]) -> dict[str, object]:
    y_levels = liquidation_map.get("y") or []
    liq_points = liquidation_map.get("liq") or []
    max_cluster = None
    max_strength = 0.0
    for point in liq_points:
        if not isinstance(point, (list, tuple)) or len(point) < 3:
            continue
        strength = float(point[2])
        if strength > max_strength:
            max_strength = strength
            max_cluster = point
    return {
        "levels_count": len(y_levels),
        "clusters_count": len(liq_points),
        "max_cluster_strength": max_strength,
        "max_cluster": max_cluster,
    }
