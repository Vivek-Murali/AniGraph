"""KissAnime historical/compliance monitor using Wikipedia's public REST summary API."""

from __future__ import annotations

from typing import Any

from scraper.models import SourceTelemetry
from scraper.sources.base import (
    BaseSourceScraper,
    ScrapeResult,
    response_size,
    utc_now_iso,
)

WIKIPEDIA_KISSANIME_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/KissAnime"

COMPLIANCE_POLICY = (
    "Original KissAnime shut down on August 14, 2020. "
    "This pipeline explicitly refuses to scrape unofficial clone or piracy domains "
    "and instead tracks verified archival status via Wikipedia's public summary API."
)


def parse_kissanime_summary(payload: dict[str, Any]) -> dict[str, Any]:
    """Extract verified archival metadata from Wikipedia's REST summary payload."""
    content_urls = (payload.get("content_urls") or {}).get("desktop") or {}
    return {
        "title": payload.get("title") or "KissAnime",
        "description": payload.get("description") or "Defunct anime streaming website",
        "extract": payload.get("extract") or "",
        "canonical_url": content_urls.get("page") or "https://en.wikipedia.org/wiki/KissAnime",
        "shutdown_date": "2020-08-14",
        "compliance_policy": COMPLIANCE_POLICY,
        "unofficial_clones_scraped": False,
        "last_revision_timestamp": payload.get("timestamp"),
    }


class KissAnimeArchiveScraper(BaseSourceScraper):
    """Historical reference monitor for defunct KissAnime (no piracy/clone scraping)."""

    source_id = "kissanime"
    source_name = "KissAnime (Archived)"
    category = "archived_reference"
    target_url = WIKIPEDIA_KISSANIME_URL
    fetcher_mode = "Scrapling Fetcher + Wikipedia Summary API"

    def scrape(self) -> ScrapeResult:
        retrieved_at = utc_now_iso()
        try:
            resp, latency_ms = self._get(
                self.target_url,
                headers={"Accept": "application/json"},
            )
            http_status = int(resp.status)
            size_bytes = response_size(resp)
            if http_status != 200:
                return ScrapeResult(
                    telemetry=SourceTelemetry(
                        source_id=self.source_id,
                        source_name=self.source_name,
                        category=self.category,
                        target_url=self.target_url,
                        fetcher_mode=self.fetcher_mode,
                        status="defunct_archived",
                        http_status=http_status,
                        latency_ms=latency_ms,
                        payload_bytes=size_bytes,
                        notes=f"{COMPLIANCE_POLICY} (Wikipedia summary returned HTTP {http_status}.)",
                        retrieved_at_utc=retrieved_at,
                        metadata={
                            "title": "KissAnime",
                            "shutdown_date": "2020-08-14",
                            "compliance_policy": COMPLIANCE_POLICY,
                            "unofficial_clones_scraped": False,
                        },
                    )
                )

            payload = resp.json()
            meta = parse_kissanime_summary(payload)
            telemetry = SourceTelemetry(
                source_id=self.source_id,
                source_name=self.source_name,
                category=self.category,
                target_url=self.target_url,
                fetcher_mode=self.fetcher_mode,
                status="defunct_archived",
                http_status=http_status,
                latency_ms=latency_ms,
                payload_bytes=size_bytes,
                input_records=0,
                accepted_records=0,
                quarantined_records=0,
                skipped_records=0,
                notes=COMPLIANCE_POLICY,
                retrieved_at_utc=retrieved_at,
                metadata=meta,
            )
            return ScrapeResult(telemetry=telemetry)
        except Exception as exc:
            return self._error_result(exc, retrieved_at=retrieved_at, status="defunct_archived")
