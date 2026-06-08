from __future__ import annotations


def evaluate_prediction(prediction, observed_prices):
    entry_price = prediction["entry_price"]
    variant = prediction.get("variant", "final")
    direction = prediction["direction"]
    target_price = prediction["target_price"]
    final_price = observed_prices[-1]
    if direction == "up":
        direction_correct = final_price >= entry_price
        target_hit = any(price >= target_price for price in observed_prices)
        probability_grade = "well_calibrated" if prediction["probabilities"]["up"] >= 0.6 and direction_correct else "overconfident"
    elif direction == "down":
        direction_correct = final_price <= entry_price
        target_hit = any(price <= target_price for price in observed_prices)
        probability_grade = "well_calibrated" if prediction["probabilities"]["down"] >= 0.6 and direction_correct else "overconfident"
    else:
        direction_correct = abs(final_price - entry_price) / entry_price <= 0.01
        target_hit = not direction_correct
        probability_grade = "well_calibrated" if prediction["probabilities"]["range"] >= 0.4 and direction_correct else "uncertain"

    return {
        "symbol": prediction["symbol"],
        "horizon": prediction["horizon"],
        "variant": variant,
        "direction_correct": direction_correct,
        "target_hit": target_hit,
        "probability_grade": probability_grade,
        "max_price": max(observed_prices),
        "min_price": min(observed_prices),
        "close_price": final_price,
    }
