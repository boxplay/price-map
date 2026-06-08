from __future__ import annotations

from coinglass_monitor.providers.base import ProviderError


class CompositeProvider:
    def __init__(self, providers):
        self.providers = providers

    def fetch_coin_state(self, symbol):
        errors: list[str] = []
        for provider in self.providers:
            try:
                state = provider.fetch_coin_state(symbol)
                state["source"] = getattr(provider, "name", "unknown")
                return state
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{getattr(provider, 'name', 'unknown')}: {exc}")
        raise ProviderError("; ".join(errors) or "no provider available")

    def fetch_price_window(self, symbol: str, interval: str = "5m", limit: int = 24) -> list[float]:
        errors: list[str] = []
        for provider in self.providers:
            try:
                return provider.fetch_price_window(symbol, interval=interval, limit=limit)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{getattr(provider, 'name', 'unknown')}: {exc}")
        raise ProviderError("; ".join(errors) or "no provider available")
