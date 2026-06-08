import json

from coinglass_monitor.llm import LLMReviewer, OpenAICompatibleClient


class FakeResponse:
    def __init__(self, payload: dict[str, object]):
        self.payload = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_openai_compatible_client_returns_message_content():
    client = OpenAICompatibleClient(
        base_url="https://api.example.com/v1",
        api_key="sk-test",
        model="gpt-4o-mini",
        timeout_seconds=20,
    )

    def fake_opener(request, timeout=20):
        return FakeResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": "{\"direction_overrides\":{\"2h\":\"range\"},\"summary\":\"先观望\"}"
                        }
                    }
                ]
            }
        )

    content = client.chat_json(
        messages=[{"role": "user", "content": "ping"}],
        opener=fake_opener,
    )
    assert content["direction_overrides"]["2h"] == "range"
    assert content["summary"] == "先观望"


def test_llm_reviewer_overrides_prediction_direction():
    class StubClient:
        def chat_json(self, messages, opener=None):
            return {
                "direction_overrides": {"1h": "range", "2h": "range", "4h": "down"},
                "summary": "2h 暂时观望",
                "reason": "指标分歧明显",
                "trade_veto": True,
                "trade_veto_reason": "强信号不足",
            }

    reviewer = LLMReviewer(StubClient())
    prediction = {
        "symbol": "ETHUSDT",
        "horizons": {
            "1h": {"direction": "up", "bias_direction": "up", "probabilities": {"up": 0.52, "down": 0.30, "range": 0.18}},
            "2h": {"direction": "up", "bias_direction": "up", "probabilities": {"up": 0.52, "down": 0.30, "range": 0.18}},
            "4h": {"direction": "up", "bias_direction": "up", "probabilities": {"up": 0.52, "down": 0.30, "range": 0.18}},
        },
    }
    snapshot = {"symbol": "ETHUSDT", "price": 100.0}
    updated = reviewer.refine_prediction("ETHUSDT", snapshot, prediction)
    assert updated["horizons"]["2h"]["direction"] == "range"
    assert updated["horizons"]["4h"]["direction"] == "down"
    assert updated["horizons"]["2h"]["llm_reason"] == "指标分歧明显"
    assert updated["llm_review"]["summary"] == "2h 暂时观望"
    assert updated["llm_review"]["trade_veto"] is True
    assert updated["llm_review"]["trade_veto_reason"] == "强信号不足"


def test_llm_reviewer_falls_back_to_default_summary_when_model_returns_empty():
    class StubClient:
        def chat_json(self, messages, opener=None):
            return {}

    reviewer = LLMReviewer(StubClient())
    prediction = {
        "symbol": "BTCUSDT",
        "horizons": {
            "1h": {"direction": "down", "bias_direction": "down", "probabilities": {"up": 0.2, "down": 0.6, "range": 0.2}},
            "2h": {"direction": "down", "bias_direction": "down", "probabilities": {"up": 0.2, "down": 0.6, "range": 0.2}},
            "4h": {"direction": "down", "bias_direction": "down", "probabilities": {"up": 0.2, "down": 0.6, "range": 0.2}},
        },
    }
    updated = reviewer.refine_prediction("BTCUSDT", {"symbol": "BTCUSDT", "price": 100.0}, prediction)
    assert updated["horizons"]["2h"]["direction"] == "down"
    assert updated["llm_review"]["summary"] == "LLM 未调整，沿用规则层判断"
    assert updated["llm_review"]["trade_veto"] is False


def test_llm_reviewer_does_not_break_pipeline_on_exception():
    class BrokenClient:
        def chat_json(self, messages, opener=None):
            raise RuntimeError("timeout")

    reviewer = LLMReviewer(BrokenClient())
    prediction = {
        "symbol": "SOLUSDT",
        "horizons": {
            "1h": {"direction": "up", "bias_direction": "up", "probabilities": {"up": 0.7, "down": 0.1, "range": 0.2}},
            "2h": {"direction": "up", "bias_direction": "up", "probabilities": {"up": 0.7, "down": 0.1, "range": 0.2}},
            "4h": {"direction": "up", "bias_direction": "up", "probabilities": {"up": 0.7, "down": 0.1, "range": 0.2}},
        },
    }
    updated = reviewer.refine_prediction("SOLUSDT", {"symbol": "SOLUSDT", "price": 100.0}, prediction)
    assert updated["horizons"]["2h"]["direction"] == "up"
    assert updated["llm_review"]["enabled"] is True
    assert updated["llm_review"]["error"] == "timeout"
