from __future__ import annotations

import math


def sma(values: list[float], window: int) -> float:
    if len(values) < window:
        raise ValueError("not enough values for sma")
    slice_values = values[-window:]
    return sum(slice_values) / window


def ema(values: list[float], window: int) -> float:
    if len(values) < window:
        raise ValueError("not enough values for ema")
    multiplier = 2 / (window + 1)
    current = sum(values[:window]) / window
    for value in values[window:]:
        current = ((value - current) * multiplier) + current
    return current


def macd(values: list[float], fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[float, float, float]:
    if len(values) < slow:
        raise ValueError("not enough values for macd")
    macd_line_series: list[float] = []
    for index in range(slow, len(values) + 1):
        subset = values[:index]
        macd_line_series.append(ema(subset, fast) - ema(subset, slow))
    if len(macd_line_series) < signal:
        signal_line = sum(macd_line_series) / len(macd_line_series)
    else:
        signal_line = ema(macd_line_series, signal)
    macd_line = macd_line_series[-1]
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def standard_deviation(values: list[float]) -> float:
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    return math.sqrt(variance)


def bollinger_bands(values: list[float], window: int = 20, multiplier: float = 2.0) -> tuple[float, float, float]:
    if len(values) < window:
        raise ValueError("not enough values for bollinger_bands")
    slice_values = values[-window:]
    mid = sma(values, window)
    deviation = standard_deviation(slice_values)
    upper = mid + (deviation * multiplier)
    lower = mid - (deviation * multiplier)
    return mid, upper, lower


def pct_change(current: float, previous: float) -> float:
    if previous == 0:
        return 0.0
    return ((current - previous) / previous) * 100


def volume_ratio(volume_series: list[float], window: int = 20) -> float:
    if len(volume_series) < window + 1:
        raise ValueError("not enough values for volume ratio")
    baseline = sum(volume_series[-(window + 1):-1]) / window
    if baseline == 0:
        return 1.0
    return volume_series[-1] / baseline
