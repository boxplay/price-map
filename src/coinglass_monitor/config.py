from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path
import os


def _load_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


@dataclass(frozen=True)
class AppConfig:
    symbols: tuple[str, ...]
    base_currency: str
    data_dir: Path
    sqlite_path: Path
    snapshot_dir: Path
    default_provider: str
    bybit_base_url: str
    bitget_base_url: str
    coinalyze_base_url: str
    coinalyze_api_key: str
    coinalyze_exchange_preferences: tuple[str, ...]
    coinglass_base_url: str
    coinglass_api_key: str
    coinglass_exchange_list: str
    coinglass_liquidation_range: str
    dingtalk_webhook: str
    dingtalk_secret: str
    prediction_threshold: float
    confluence_min_score: int
    rr_min_ratio: float
    liquidation_proxy_enabled: bool
    log_level: str
    http_retries: int
    http_retry_delay: float
    llm_analysis_enabled: bool
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_timeout_seconds: int
    summary_interval_seconds: int
    strong_signal_threshold: float
    strong_signal_cooldown_seconds: int

    @classmethod
    def from_mapping(cls, values: dict[str, str]) -> "AppConfig":
        symbols = tuple(
            symbol.strip().upper()
            for symbol in values.get("SYMBOLS", "BTCUSDT,ETHUSDT,SOLUSDT").split(",")
            if symbol.strip()
        )
        data_dir = Path(values.get("DATA_DIR", "./data"))
        sqlite_path = Path(values.get("SQLITE_PATH", str(data_dir / "monitor.db")))
        snapshot_dir = Path(values.get("SNAPSHOT_DIR", str(data_dir / "snapshots")))
        return cls(
            symbols=symbols,
            base_currency=values.get("BASE_CURRENCY", "USDT"),
            data_dir=data_dir,
            sqlite_path=sqlite_path,
            snapshot_dir=snapshot_dir,
            default_provider=values.get("DEFAULT_PROVIDER", "bybit"),
            bybit_base_url=values.get("BYBIT_BASE_URL", "https://api.bybit.com"),
            bitget_base_url=values.get("BITGET_BASE_URL", "https://api.bitget.com"),
            coinalyze_base_url=values.get("COINALYZE_BASE_URL", "https://api.coinalyze.net/v1"),
            coinalyze_api_key=values.get("COINALYZE_API_KEY", ""),
            coinalyze_exchange_preferences=tuple(
                part.strip().lower()
                for part in values.get("COINALYZE_EXCHANGE_PREFERENCES", "binance,bybit,okx,bitget").split(",")
                if part.strip()
            ),
            coinglass_base_url=values.get("COINGLASS_BASE_URL", "https://open-api-v4.coinglass.com"),
            coinglass_api_key=values.get("COINGLASS_API_KEY", ""),
            coinglass_exchange_list=values.get("COINGLASS_EXCHANGE_LIST", "Binance,OKX,Bybit,Bitget"),
            coinglass_liquidation_range=values.get("COINGLASS_LIQUIDATION_RANGE", "1d"),
            dingtalk_webhook=values.get("DINGTALK_WEBHOOK", ""),
            dingtalk_secret=values.get("DINGTALK_SECRET", ""),
            prediction_threshold=float(values.get("PREDICTION_THRESHOLD", "0.68")),
            confluence_min_score=int(values.get("CONFLUENCE_MIN_SCORE", "3")),
            rr_min_ratio=float(values.get("RR_MIN_RATIO", "1.2")),
            liquidation_proxy_enabled=values.get("LIQUIDATION_PROXY_ENABLED", "true").lower() == "true",
            log_level=values.get("LOG_LEVEL", "INFO").upper(),
            http_retries=int(values.get("HTTP_RETRIES", "3")),
            http_retry_delay=float(values.get("HTTP_RETRY_DELAY", "0.5")),
            llm_analysis_enabled=values.get("LLM_ANALYSIS_ENABLED", "false").lower() == "true",
            llm_base_url=values.get("LLM_BASE_URL", ""),
            llm_api_key=values.get("LLM_API_KEY", ""),
            llm_model=values.get("LLM_MODEL", "gpt-4o-mini"),
            llm_timeout_seconds=int(values.get("LLM_TIMEOUT_SECONDS", "20")),
            summary_interval_seconds=int(values.get("SUMMARY_INTERVAL_SECONDS", "1800")),
            strong_signal_threshold=float(values.get("STRONG_SIGNAL_THRESHOLD", "0.75")),
            strong_signal_cooldown_seconds=int(values.get("STRONG_SIGNAL_COOLDOWN_SECONDS", "900")),
        )

    @classmethod
    def from_env(cls, env_path: Path | None = None) -> "AppConfig":
        env_file = env_path or Path(".env")
        file_values = _load_env_file(env_file)
        merged = {**file_values, **dict(os.environ)}
        return cls.from_mapping(merged)

    def log_level_value(self) -> int:
        return getattr(logging, self.log_level, logging.INFO)
