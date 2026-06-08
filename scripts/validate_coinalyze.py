from __future__ import annotations

import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from coinglass_monitor.config import AppConfig  # noqa: E402
from coinglass_monitor.providers.coinalyze import CoinalyzeClient, CoinalyzeEnricher  # noqa: E402


def main() -> int:
    config = AppConfig.from_env(ROOT / ".env")
    if not config.coinalyze_api_key:
        print("Missing COINALYZE_API_KEY in .env", file=sys.stderr)
        return 1

    client = CoinalyzeClient(
        api_key=config.coinalyze_api_key,
        base_url=config.coinalyze_base_url,
        retries=config.http_retries,
        retry_delay=config.http_retry_delay,
    )
    enricher = CoinalyzeEnricher(
        client=client,
        exchange_preferences=config.coinalyze_exchange_preferences,
    )

    summary: dict[str, object] = {"symbols": {}}
    for symbol in config.symbols:
        base_snapshot = {
            "symbol": symbol,
            "price": 0.0,
            "open_interest": 0.0,
            "open_interest_change_pct": 0.0,
            "long_short_ratio": 0.0,
            "liquidation_bias": 0.0,
            "funding_rate": 0.0,
            "metadata": {},
        }
        enriched = enricher.enrich(base_snapshot)
        summary["symbols"][symbol] = {
            "open_interest": enriched.get("open_interest"),
            "open_interest_change_pct": enriched.get("open_interest_change_pct"),
            "long_short_ratio": enriched.get("long_short_ratio"),
            "funding_rate": enriched.get("funding_rate"),
            "liquidation_bias": enriched.get("liquidation_bias"),
            "metadata": enriched.get("metadata", {}),
        }

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
