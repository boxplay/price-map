from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class CoinState:
    symbol: str
    price: float
    closes: list[float]
    volume_series: list[float]
    open_interest: float
    open_interest_change_pct: float
    long_short_ratio: float
    liquidation_bias: float
    source: str = ""
    metadata: dict[str, object] = field(default_factory=dict)

