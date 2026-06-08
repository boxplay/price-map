from __future__ import annotations

from coinglass_monitor.providers.base import BaseProvider, ProviderError
from coinglass_monitor.providers.http import get_json


class BitgetProvider(BaseProvider):
    name = "bitget"

    def __init__(self, base_url: str = "https://api.bitget.com"):
        self.base_url = base_url.rstrip("/")

    def _symbol_params(self, symbol: str) -> dict[str, str]:
        return {"symbol": symbol, "productType": "USDT-FUTURES"}

    def _get_candles(self, symbol: str, granularity: str = "15m", limit: int = 60) -> list[list[str]]:
        payload = get_json(
            f"{self.base_url}/api/v2/mix/market/candles",
            params={**self._symbol_params(symbol), "granularity": granularity, "limit": limit},
        )
        rows = payload.get("data", [])
        if not rows:
            raise ProviderError(f"empty bitget candles for {symbol}")
        return list(reversed(rows))

    def _granularity(self, interval: str) -> str:
        mapping = {"5m": "5m", "15m": "15m", "1h": "1H", "4h": "4H"}
        return mapping[interval]

    def _get_open_interest(self, symbol: str) -> tuple[float, float]:
        payload = get_json(
            f"{self.base_url}/api/v2/mix/market/open-interest",
            params=self._symbol_params(symbol),
        )
        data = payload.get("data", {})
        current = float(data.get("size", 0.0))
        return current, 0.0

    def _get_long_short_ratio(self, symbol: str) -> float:
        payload = get_json(
            f"{self.base_url}/api/v2/mix/market/account-long-short",
            params={**self._symbol_params(symbol), "period": "15m", "limit": 1},
        )
        rows = payload.get("data", [])
        if not rows:
            raise ProviderError(f"empty bitget long short ratio for {symbol}")
        buy_ratio = float(rows[0].get("longAccountRatio", 0.0))
        sell_ratio = float(rows[0].get("shortAccountRatio", 0.0))
        if sell_ratio == 0:
            return buy_ratio
        return buy_ratio / sell_ratio

    def fetch_coin_state(self, symbol: str) -> dict[str, object]:
        rows = self._get_candles(symbol)
        closes = [float(row[4]) for row in rows]
        volumes = [float(row[5]) for row in rows]
        open_interest, oi_change_pct = self._get_open_interest(symbol)
        long_short_ratio = self._get_long_short_ratio(symbol)
        return {
            "symbol": symbol,
            "price": closes[-1],
            "closes": closes,
            "volume_series": volumes,
            "open_interest": open_interest,
            "open_interest_change_pct": oi_change_pct,
            "long_short_ratio": long_short_ratio,
            "liquidation_bias": 0.0,
            "metadata": {"exchange": "bitget"},
        }

    def fetch_price_window(self, symbol: str, interval: str = "5m", limit: int = 24) -> list[float]:
        rows = self._get_candles(symbol, granularity=self._granularity(interval), limit=limit)
        return [float(row[4]) for row in rows]
