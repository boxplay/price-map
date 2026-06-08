from __future__ import annotations

import json
import logging
from urllib.request import Request, urlopen


logger = logging.getLogger(__name__)


class OpenAICompatibleClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout_seconds: int = 20):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    def chat_json(self, messages, opener=urlopen) -> dict[str, object]:
        payload = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "temperature": 0,
                "response_format": {"type": "json_object"},
            }
        ).encode("utf-8")
        request = Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )
        with opener(request, timeout=self.timeout_seconds) as response:
            response_payload = json.loads(response.read().decode("utf-8"))
        return json.loads(response_payload["choices"][0]["message"]["content"])


class LLMReviewer:
    def __init__(self, client: OpenAICompatibleClient):
        self.client = client

    def refine_prediction(self, symbol: str, snapshot: dict[str, object], prediction: dict[str, object]) -> dict[str, object]:
        updated = dict(prediction)
        updated["horizons"] = {name: dict(payload) for name, payload in prediction["horizons"].items()}
        try:
            response = self.client.chat_json(
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a crypto market reviewer for an automated trading monitor. "
                            "Return strict JSON only. Required keys: "
                            "direction_overrides, summary, reason, trade_veto, trade_veto_reason. "
                            "direction_overrides may contain 1h,2h,4h with values up/down/range. "
                            "If confidence is weak or signals conflict, prefer range and set trade_veto=true. "
                            "If no override is needed, return empty direction_overrides but still fill summary and reason."
                        ),
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            {
                                "symbol": symbol,
                                "snapshot": {
                                    "price": snapshot.get("price"),
                                    "open_interest_change_pct": snapshot.get("open_interest_change_pct"),
                                    "long_short_ratio": snapshot.get("long_short_ratio"),
                                    "liquidation_bias": snapshot.get("liquidation_bias"),
                                    "funding_rate": snapshot.get("funding_rate"),
                                    "macd_histogram": snapshot.get("macd_histogram"),
                                    "ma20_gap_pct": snapshot.get("ma20_gap_pct"),
                                    "boll_position": snapshot.get("boll_position"),
                                    "volume_ratio": snapshot.get("volume_ratio"),
                                },
                                "prediction": prediction["horizons"],
                            },
                            ensure_ascii=False,
                        ),
                    },
                ]
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM review failed for %s: %s", symbol, exc)
            updated["llm_review"] = {
                "enabled": True,
                "summary": "LLM 复核失败，沿用规则层判断",
                "trade_veto": False,
                "trade_veto_reason": "",
                "error": str(exc),
            }
            return updated
        overrides = response.get("direction_overrides", {})
        reason = str(response.get("reason", "")).strip()
        summary = str(response.get("summary", "")).strip()
        trade_veto = bool(response.get("trade_veto", False))
        trade_veto_reason = str(response.get("trade_veto_reason", "")).strip()
        for horizon_name, direction in overrides.items():
            if horizon_name not in updated["horizons"]:
                continue
            if direction not in {"up", "down", "range"}:
                continue
            updated["horizons"][horizon_name]["direction"] = direction
            if direction in {"up", "down"}:
                updated["horizons"][horizon_name]["bias_direction"] = direction
            if reason:
                updated["horizons"][horizon_name]["llm_reason"] = reason
        if not summary and not reason:
            summary = "LLM 未调整，沿用规则层判断"
        updated["llm_review"] = {
            "enabled": True,
            "summary": summary or reason,
            "trade_veto": trade_veto,
            "trade_veto_reason": trade_veto_reason,
        }
        return updated
