from __future__ import annotations


def summarize_prediction(symbol: str, price: float, prediction: dict[str, object]) -> str:
    horizon = prediction["horizons"]["2h"]
    direction_map = {"up": "偏多", "down": "偏空", "range": "震荡"}
    if horizon["direction"] == "range" and horizon.get("bias_direction") in {"up", "down"}:
        bias = direction_map[horizon["bias_direction"]]
        top_probability = horizon["probabilities"][horizon["bias_direction"]] * 100
        return f"{symbol} 当前价格 {price:.4f}，2h 暂时观望，当前{bias}概率 {top_probability:.1f}%，但未达强信号阈值"
    direction = direction_map[horizon["direction"]]
    probability = horizon["probabilities"][horizon["direction"]] * 100
    return f"{symbol} 当前价格 {price:.4f}，2h 判断 {direction}，概率 {probability:.1f}%"
