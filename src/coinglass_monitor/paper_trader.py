from __future__ import annotations


def maybe_open_trade(equity, symbol, price, prediction, min_probability: float = 0.68):
    if prediction.get("llm_review", {}).get("trade_veto"):
        return None
    horizon = prediction["horizons"]["2h"]
    direction = horizon["direction"]
    if direction == "range":
        return None
    direction_probability = horizon["probabilities"][direction]
    if direction_probability < min_probability:
        return None
    if not horizon["confluence_passed"]:
        return None
    if not horizon["reward_risk_passed"]:
        return None

    margin = equity * 0.01
    leverage = 100
    notional = margin * leverage
    stop_loss = price * (0.98 if direction == "up" else 1.02)
    liquidation_price = price * (0.99 if direction == "up" else 1.01)
    return {
        "symbol": symbol,
        "direction": direction,
        "entry_price": price,
        "target_price": horizon["target_price"],
        "stop_loss": stop_loss,
        "liquidation_price": liquidation_price,
        "margin": margin,
        "leverage": leverage,
        "notional": notional,
        "horizon": "2h",
    }


def close_trade(trade, observed_prices, close_reason: str, due: bool = False):
    direction = trade["direction"]
    target_price = trade["target_price"]
    stop_loss = trade["stop_loss"]
    liquidation_price = trade["liquidation_price"]

    for price in observed_prices:
        if direction == "up":
            if price <= liquidation_price:
                return {"status": "liquidated", "exit_price": price, "close_reason": close_reason}
            if price <= stop_loss:
                return {"status": "stop_loss", "exit_price": price, "close_reason": close_reason}
            if price >= target_price:
                return {"status": "take_profit", "exit_price": price, "close_reason": close_reason}
        else:
            if price >= liquidation_price:
                return {"status": "liquidated", "exit_price": price, "close_reason": close_reason}
            if price >= stop_loss:
                return {"status": "stop_loss", "exit_price": price, "close_reason": close_reason}
            if price <= target_price:
                return {"status": "take_profit", "exit_price": price, "close_reason": close_reason}

    if due:
        return {"status": "expired", "exit_price": observed_prices[-1], "close_reason": close_reason}
    return None
