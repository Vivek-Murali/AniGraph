"""Shared Scrapling source adapter base class and helpers."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from scrapling.fetchers import Fetcher

from scraper.models import (
    NewsItem,
    QuarantinedRecord,
    SourceAssertion,
    SourceCategory,
    SourceTelemetry,
)

DEFAULT_TIMEOUT_SECONDS = 15

DEFAULT_HEADERS = {
    "User-Agent": "AniGraph-ResearchScraper/0.1 (+https://github.com/anigraph; polite-educational-use)",
    "Accept-Language": "en-US,en;q=0.9",
}

_ANTIBOT_MARKERS = (
    "just a moment",
    "cf-browser-verification",
    "attention required! | cloudflare",
    "verify you are human",
    "checking your browser before accessing",
    "ddos-guard",
    "enable javascript and cookies to continue",
)


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def is_antibot_challenge(status_code: int | None, body_text: str) -> bool:
    """Detect HTTP rate limits, blocks, or browser anti-bot challenge pages without bypassing."""
    if status_code in (403, 429, 503):
        return True
    sample = (body_text or "")[:6000].lower()
    if any(marker in sample for marker in _ANTIBOT_MARKERS):
        return True
    return False


def response_text(response: Any) -> str:
    """Safely extract decoded HTML/text from a Scrapling Response."""
    html = getattr(response, "html_content", None)
    if isinstance(html, str) and html:
        return html
    body = getattr(response, "body", b"")
    if isinstance(body, (bytes, bytearray)):
        return body.decode("utf-8", errors="replace")
    return str(body or "")


def response_size(response: Any) -> int:
    """Return payload size in bytes."""
    body = getattr(response, "body", b"")
    if isinstance(body, (bytes, bytearray)):
        return len(body)
    return len(response_text(response).encode("utf-8", errors="replace"))


@dataclass
class ScrapeResult:
    """Output bundle returned by every source adapter."""

    telemetry: SourceTelemetry
    assertions: list[SourceAssertion] = field(default_factory=list)
    news: list[NewsItem] = field(default_factory=list)
    quarantined: list[QuarantinedRecord] = field(default_factory=list)
    raw_html_preview: str = ""


class BaseSourceScraper(ABC):
    """Base contract for all AniGraph Scrapling adapters."""

    source_id: str
    source_name: str
    category: SourceCategory
    target_url: str
    fetcher_mode: str

    def _get(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> tuple[Any, float]:
        merged = {**DEFAULT_HEADERS, **(headers or {})}
        t0 = time.perf_counter()
        resp = Fetcher.get(
            url,
            headers=merged,
            timeout=timeout,
            follow_redirects=True,
            stealthy_headers=False,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return resp, latency_ms

    def _post_json(
        self,
        url: str,
        *,
        json_body: dict[str, Any],
        headers: dict[str, str] | None = None,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> tuple[Any, float]:
        merged = {
            **DEFAULT_HEADERS,
            "Content-Type": "application/json",
            "Accept": "application/json",
            **(headers or {}),
        }
        t0 = time.perf_counter()
        resp = Fetcher.post(
            url,
            json=json_body,
            headers=merged,
            timeout=timeout,
            follow_redirects=True,
            stealthy_headers=False,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return resp, latency_ms

    def _error_result(
        self,
        exc: Exception,
        *,
        retrieved_at: str,
        latency_ms: float = 0.0,
        status: str = "error",
        http_status: int | None = None,
    ) -> ScrapeResult:
        telemetry = SourceTelemetry(
            source_id=self.source_id,
            source_name=self.source_name,
            category=self.category,
            target_url=self.target_url,
            fetcher_mode=self.fetcher_mode,
            status=status,  # type: ignore[arg-type]
            http_status=http_status,
            latency_ms=latency_ms,
            payload_bytes=0,
            input_records=0,
            accepted_records=0,
            quarantined_records=0,
            skipped_records=0,
            notes=f"{type(exc).__name__}: {exc}",
            retrieved_at_utc=retrieved_at,
            metadata={},
        )
        return ScrapeResult(telemetry=telemetry)

    @abstractmethod
    def scrape(self) -> ScrapeResult:
        """Execute the live fetch and return a ScrapeResult."""
