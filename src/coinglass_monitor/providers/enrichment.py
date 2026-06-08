from __future__ import annotations

import logging


logger = logging.getLogger(__name__)


class SequentialEnricher:
    def __init__(self, enrichers):
        self.enrichers = [enricher for enricher in enrichers if enricher is not None]

    def enrich(self, snapshot: dict[str, object]) -> dict[str, object]:
        enriched = dict(snapshot)
        for enricher in self.enrichers:
            try:
                enriched = enricher.enrich(enriched)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Skipping failed enricher %s: %s", enricher.__class__.__name__, exc)
        return enriched
