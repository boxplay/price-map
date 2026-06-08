from __future__ import annotations


ACTIONABLE_DIRECTION_THRESHOLD = 0.55


def _normalize_probabilities(up_score: float, down_score: float, range_score: float) -> dict[str, float]:
    total = up_score + down_score + range_score
    return {
        "up": up_score / total,
        "down": down_score / total,
        "range": range_score / total,
    }


def _direction_from_probabilities(probabilities: dict[str, float]) -> str:
    strongest = max(probabilities, key=probabilities.get)
    if strongest != "range" and probabilities[strongest] < ACTIONABLE_DIRECTION_THRESHOLD:
        return "range"
    return strongest


def build_prediction(snapshot):
    score = 0.0
    confluence_hits = 0

    signal_checks = [
        snapshot.get("macd_histogram", 0.0) > 0,
        snapshot.get("ma20_gap_pct", 0.0) > 0,
        snapshot.get("boll_position", 0.5) > 0.6,
        snapshot.get("volume_ratio", 1.0) > 1.1,
        snapshot.get("open_interest_change_pct", 0.0) > 0,
        snapshot.get("long_short_ratio", 1.0) > 1.0,
        snapshot.get("liquidation_bias", 0.0) >= 0,
    ]
    weights = [1.0, 1.0, 0.8, 0.8, 1.0, 0.8, 0.6]
    for passed, weight in zip(signal_checks, weights, strict=True):
        if passed:
            score += weight
            confluence_hits += 1
        else:
            score -= weight

    up_score = max(1.0, 5.0 + score)
    down_score = max(1.0, 5.0 - score)
    range_score = max(1.0, 2.5 + abs(snapshot.get("boll_position", 0.5) - 0.5))
    probabilities = _normalize_probabilities(up_score, down_score, range_score)
    bias_direction = max(("up", "down"), key=lambda key: probabilities[key])
    direction = _direction_from_probabilities(probabilities)
    price = snapshot["price"]
    target_multiplier = 1.02 if direction == "up" else 0.98 if direction == "down" else 1.0
    target_price = price * target_multiplier
    downside_target = price * 0.98
    upside_target = price * 1.02
    confidence = "high" if probabilities[direction] >= 0.68 else "medium" if probabilities[direction] >= 0.55 else "low"
    reward_risk_passed = abs((target_price - price) / price) >= 0.02

    def horizon_payload(scale: float) -> dict[str, object]:
        adjusted_target = price + ((target_price - price) * scale)
        return {
            "direction": direction,
            "bias_direction": bias_direction,
            "probabilities": probabilities,
            "target_price": adjusted_target,
            "bullish_target": price + ((upside_target - price) * scale),
            "bearish_target": price + ((downside_target - price) * scale),
            "confidence": confidence,
            "confluence_passed": confluence_hits >= 4,
            "reward_risk_passed": reward_risk_passed,
        }

    return {
        "symbol": snapshot["symbol"],
        "score": round(score, 4),
        "confluence_hits": confluence_hits,
        "horizons": {
            "1h": horizon_payload(0.5),
            "2h": horizon_payload(1.0),
            "4h": horizon_payload(1.8),
        },
        "support": downside_target,
        "resistance": upside_target,
    }
