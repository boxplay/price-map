from __future__ import annotations

from abc import ABC, abstractmethod


class ProviderError(RuntimeError):
    """Raised when a provider cannot serve the requested data."""


class BaseProvider(ABC):
    name = "base"

    @abstractmethod
    def fetch_coin_state(self, symbol: str) -> dict[str, object]:
        raise NotImplementedError

    @abstractmethod
    def fetch_price_window(self, symbol: str, interval: str = "5m", limit: int = 24) -> list[float]:
        raise NotImplementedError
