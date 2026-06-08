from pathlib import Path

from coinglass_monitor.config import AppConfig


def test_default_symbols_are_loaded():
    cfg = AppConfig.from_mapping({})
    assert cfg.symbols == ("BTCUSDT", "ETHUSDT", "SOLUSDT")
    assert cfg.base_currency == "USDT"


def test_env_file_values_are_loaded(tmp_path, monkeypatch):
    env_path = tmp_path / ".env"
    env_path.write_text("SYMBOLS=BTCUSDT,ETHUSDT\nLOG_LEVEL=DEBUG\n", encoding="utf-8")
    monkeypatch.delenv("SYMBOLS", raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    cfg = AppConfig.from_env(env_path=env_path)
    assert cfg.symbols == ("BTCUSDT", "ETHUSDT")
    assert cfg.log_level == "DEBUG"


def test_llm_values_are_loaded():
    cfg = AppConfig.from_mapping(
        {
            "LLM_ANALYSIS_ENABLED": "true",
            "LLM_BASE_URL": "https://api.example.com/v1",
            "LLM_API_KEY": "sk-test",
            "LLM_MODEL": "gpt-4o-mini",
            "LLM_TIMEOUT_SECONDS": "22",
        }
    )
    assert cfg.llm_analysis_enabled is True
    assert cfg.llm_base_url == "https://api.example.com/v1"
    assert cfg.llm_api_key == "sk-test"
    assert cfg.llm_model == "gpt-4o-mini"
    assert cfg.llm_timeout_seconds == 22


def test_notification_values_are_loaded():
    cfg = AppConfig.from_mapping(
        {
            "SUMMARY_INTERVAL_SECONDS": "1800",
            "STRONG_SIGNAL_THRESHOLD": "0.78",
            "STRONG_SIGNAL_COOLDOWN_SECONDS": "900",
        }
    )
    assert cfg.summary_interval_seconds == 1800
    assert cfg.strong_signal_threshold == 0.78
    assert cfg.strong_signal_cooldown_seconds == 900
