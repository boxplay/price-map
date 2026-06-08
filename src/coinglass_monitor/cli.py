from __future__ import annotations

import argparse
import json
import logging
import time

from coinglass_monitor.config import AppConfig
from coinglass_monitor.llm import LLMReviewer, OpenAICompatibleClient
from coinglass_monitor.logging_utils import configure_logging
from coinglass_monitor.providers.bitget import BitgetProvider
from coinglass_monitor.providers.bybit import BybitProvider
from coinglass_monitor.providers.coinalyze import CoinalyzeClient, CoinalyzeEnricher
from coinglass_monitor.providers.coinglass import CoinglassClient, CoinglassEnricher
from coinglass_monitor.providers.composite import CompositeProvider
from coinglass_monitor.providers.enrichment import SequentialEnricher
from coinglass_monitor.service import AnalysisService, build_notifier


class SyntheticProvider:
    name = "synthetic"

    def fetch_coin_state(self, symbol: str) -> dict[str, object]:
        base_map = {"BTCUSDT": 105000.0, "ETHUSDT": 3800.0, "SOLUSDT": 165.0}
        base_price = base_map.get(symbol, 100.0)
        closes = [base_price * (0.99 + (index * 0.0008)) for index in range(60)]
        volumes = [1000 + (index * 10) for index in range(60)]
        return {
            "symbol": symbol,
            "price": closes[-1],
            "closes": closes,
            "volume_series": volumes,
            "open_interest": base_price * 100,
            "open_interest_change_pct": 2.5,
            "long_short_ratio": 1.12,
            "liquidation_bias": 0.25,
            "funding_rate": 0.0001,
            "metadata": {"exchange": "synthetic"},
        }

    def fetch_price_window(self, symbol: str, interval: str = "5m", limit: int = 24) -> list[float]:
        base_map = {"BTCUSDT": 105000.0, "ETHUSDT": 3800.0, "SOLUSDT": 165.0}
        base_price = base_map.get(symbol, 100.0)
        step = base_price * 0.001
        return [base_price + (index * step) for index in range(limit)]


def build_provider(config: AppConfig, dry_run: bool = False):
    if dry_run:
        return SyntheticProvider()
    return CompositeProvider(
        [
            BybitProvider(config.bybit_base_url),
            BitgetProvider(config.bitget_base_url),
        ]
    )


def build_enricher(config: AppConfig, dry_run: bool = False):
    if dry_run:
        return None
    enrichers = []
    if config.coinalyze_api_key:
        enrichers.append(
            CoinalyzeEnricher(
                client=CoinalyzeClient(
                    api_key=config.coinalyze_api_key,
                    base_url=config.coinalyze_base_url,
                    retries=config.http_retries,
                    retry_delay=config.http_retry_delay,
                ),
                exchange_preferences=config.coinalyze_exchange_preferences,
            )
        )
    if config.coinglass_api_key:
        enrichers.append(
            CoinglassEnricher(
                client=CoinglassClient(
                    api_key=config.coinglass_api_key,
                    base_url=config.coinglass_base_url,
                    retries=config.http_retries,
                    retry_delay=config.http_retry_delay,
                ),
                exchange_list=config.coinglass_exchange_list,
                liquidation_range=config.coinglass_liquidation_range,
            )
        )
    if not enrichers:
        return None
    return SequentialEnricher(enrichers)


def build_llm_reviewer(config: AppConfig, dry_run: bool = False):
    if dry_run:
        return None
    if not config.llm_analysis_enabled:
        return None
    if not config.llm_base_url or not config.llm_api_key or not config.llm_model:
        return None
    client = OpenAICompatibleClient(
        base_url=config.llm_base_url,
        api_key=config.llm_api_key,
        model=config.llm_model,
        timeout_seconds=config.llm_timeout_seconds,
    )
    return LLMReviewer(client)


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="coinglass-monitor")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_once_parser = subparsers.add_parser("run-once")
    run_once_parser.add_argument("--dry-run", action="store_true")

    run_loop_parser = subparsers.add_parser("run-loop")
    run_loop_parser.add_argument("--interval-seconds", type=int, default=900)
    run_loop_parser.add_argument("--max-runs", type=int, default=0)
    run_loop_parser.add_argument("--dry-run", action="store_true")
    return parser


def main() -> int:
    parser = build_argument_parser()
    args = parser.parse_args()
    config = AppConfig.from_env()
    configure_logging(config.log_level_value())
    logging.getLogger(__name__).info("Starting coinglass monitor command=%s dry_run=%s", args.command, getattr(args, "dry_run", False))
    service = AnalysisService(
        data_dir=config.data_dir,
        provider=build_provider(config, dry_run=args.dry_run),
        notifier=build_notifier(config),
        config=config,
        enricher=build_enricher(config, dry_run=args.dry_run),
        llm_reviewer=build_llm_reviewer(config, dry_run=args.dry_run),
    )

    if args.command == "run-once":
        payload = service.run_once(dry_run=args.dry_run)
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return 0

    if args.command == "run-loop":
        run_count = 0
        while True:
            payload = service.run_once(dry_run=args.dry_run)
            print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
            run_count += 1
            if args.max_runs and run_count >= args.max_runs:
                return 0
            time.sleep(args.interval_seconds)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
