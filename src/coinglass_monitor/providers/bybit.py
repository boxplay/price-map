from __future__ import annotations

from coinglass_monitor.providers.base import BaseProvider, ProviderError
from coinglass_monitor.providers.http import get_json


def _interval_to_bybit(interval: str) -> str:
    mapping = {"15m": "15", "5m": "5", "1h": "60", "4h": "240"}
    return mapping[interval]


class BybitProvider(BaseProvider):
    name = "bybit"

    def __init__(self, base_url: str = "https://api.bybit.com"):
        self.base_url = base_url.rstrip("/")

    def _get_kline(self, symbol: str, interval: str = "15m", limit: int = 60) -> list[list[str]]:
        payload = get_json(
            f"{self.base_url}/v5/market/kline",
            params={
                "category": "linear",
                "symbol": symbol,
                "interval": _interval_to_bybit(interval),
                "limit": limit,
            },
        )
        rows = payload.get("result", {}).get("list", [])
        if not rows:
            raise ProviderError(f"empty kline for {symbol}")
        return list(reversed(rows))

    def _get_open_interest(self, symbol: str) -> tuple[float, float]:
        payload = get_json(
            f"{self.base_url}/v5/market/open-interest",
            params={"category": "linear", "symbol": symbol, "intervalTime": "15min", "limit": 2},
        )
        rows = payload.get("result", {}).get("list", [])
        if not rows:
            raise ProviderError(f"empty open interest for {symbol}")
        current = float(rows[0]["openInterest"])
        previous = float(rows[1]["openInterest"]) if len(rows) > 1 else current
        if previous == 0:
            return current, 0.0
        return current, ((current - previous) / previous) * 100

    def _get_long_short_ratio(self, symbol: str) -> float:
        payload = get_json(
            f"{self.base_url}/v5/market/account-ratio",
            params={"category": "linear", "symbol": symbol, "period": "15min", "limit": 1},
        )
        rows = payload.get("result", {}).get("list", [])
        if not rows:
            raise ProviderError(f"empty long short ratio for {symbol}")
        buy_ratio = float(rows[0]["buyRatio"])
        sell_ratio = float(rows[0]["sellRatio"])
        if sell_ratio == 0:
            return buy_ratio
        return buy_ratio / sell_ratio

    def fetch_coin_state(self, symbol: str) -> dict[str, object]:
        kline_rows = self._get_kline(symbol, interval="15m", limit=60)
        closes = [float(row[4]) for row in kline_rows]
        volumes = [float(row[5]) for row in kline_rows]
        current_oi, oi_change_pct = self._get_open_interest(symbol)
        long_short_ratio = self._get_long_short_ratio(symbol)
        return {
            "symbol": symbol,
            "price": closes[-1],
            "closes": closes,
            "volume_series": volumes,
            "open_interest": current_oi,
            "open_interest_change_pct": oi_change_pct,
            "long_short_ratio": long_short_ratio,
            "liquidation_bias": 0.0,
            "metadata": {"exchange": "bybit"},
        }

    def fetch_price_window(self, symbol: str, interval: str = "5m", limit: int = 24) -> list[float]:
        rows = self._get_kline(symbol, interval=interval, limit=limit)
        return [float(row[4]) for row in rows]
