from coinglass_monitor.indicators import bollinger_bands


def test_bollinger_bands_use_last_20_closes():
    closes = [float(i) for i in range(1, 31)]
    mid, upper, lower = bollinger_bands(closes, window=20, multiplier=2.0)
    assert round(mid, 2) == 20.5
    assert upper > mid
    assert lower < mid

