"""Kitsu JSON:API adapter fetched via Scrapling."""

from __future__ import annotations

from typing import Any

from scraper.models import QuarantinedRecord, SourceAssertion, SourceTelemetry
from scraper.normalize import normalize_score
from scraper.sources.base import (
    BaseSourceScraper,
    ScrapeResult,
    is_antibot_challenge,
    response_size,
    response_text,
    utc_now_iso,
)

KITSU_URL = "https://kitsu.io/api/edge/anime?sort=-averageRating&page[limit]=20&include=categories"


def parse_kitsu_json(
    payload: dict[str, Any],
    *,
    retrieved_at: str,
) -> tuple[list[SourceAssertion], list[QuarantinedRecord], int]:
    """Parse a Kitsu JSON:API anime listing payload with included categories."""
    items = payload.get("data") or []
    included = payload.get("included") or []

    category_map: dict[str, str] = {}
    for inc in included:
        if inc.get("type") == "categories":
            cid = str(inc.get("id") or "")
            title = (inc.get("attributes") or {}).get("title")
            if cid and title:
                category_map[cid] = str(title).strip()

    assertions: list[SourceAssertion] = []
    quarantined: list[QuarantinedRecord] = []

    for idx, item in enumerate(items, start=1):
        try:
            attrs = item.get("attributes") or {}
            canonical = (attrs.get("canonicalTitle") or "").strip()
            if not canonical:
                raise ValueError("Missing canonicalTitle")

            titles_dict = attrs.get("titles") or {}
            abbreviated = attrs.get("abbreviatedTitles") or []
            aliases = [
                str(t).strip()
                for t in [
                    titles_dict.get("en"),
                    titles_dict.get("en_jp"),
                    titles_dict.get("en_us"),
                    titles_dict.get("ja_jp"),
                    *abbreviated,
                ]
                if t and str(t).strip()
            ]

            avg_rating_raw = attrs.get("averageRating")
            raw_score = float(avg_rating_raw) if avg_rating_raw is not None else None

            cat_refs = (
                (item.get("relationships") or {})
                .get("categories", {})
                .get("data")
                or []
            )
            genres = [
                category_map[str(ref["id"])]
                for ref in cat_refs
                if isinstance(ref, dict) and str(ref.get("id")) in category_map
            ]

            start_date = str(attrs.get("startDate") or "")
            release_year = int(start_date[:4]) if len(start_date) >= 4 and start_date[:4].isdigit() else None
            slug = attrs.get("slug") or item.get("id")

            assertions.append(
                SourceAssertion(
                    source_id="kitsu",
                    source_name="Kitsu",
                    source_record_id=str(item.get("id") or idx),
                    source_url=f"https://kitsu.io/anime/{slug}",
                    retrieved_at_utc=retrieved_at,
                    raw_title=canonical,
                    aliases=aliases,
                    raw_score=raw_score,
                    score_scale="0-100",
                    normalized_score=normalize_score(raw_score, "0-100"),
                    rank=attrs.get("ratingRank") or idx,
                    popularity_count=attrs.get("userCount"),
                    media_type=attrs.get("subtype"),
                    episodes=attrs.get("episodeCount"),
                    release_year=release_year,
                    status=attrs.get("status"),
                    genres=genres,
                    synopsis=(attrs.get("synopsis") or "")[:360] or None,
                    extra={
                        "favorites_count": attrs.get("favoritesCount"),
                        "popularity_rank": attrs.get("popularityRank"),
                        "slug": slug,
                    },
                )
            )
        except Exception as exc:
            quarantined.append(
                QuarantinedRecord(
                    source_id="kitsu",
                    reason=str(exc),
                    raw_preview=str(item)[:180],
                )
            )

    return assertions, quarantined, len(items)


class KitsuScraper(BaseSourceScraper):
    """Fetch top-rated anime and category metadata from Kitsu JSON:API."""

    source_id = "kitsu"
    source_name = "Kitsu"
    category = "api_catalog"
    target_url = KITSU_URL
    fetcher_mode = "Scrapling Fetcher + JSON:API"

    def scrape(self) -> ScrapeResult:
        retrieved_at = utc_now_iso()
        try:
            resp, latency_ms = self._get(
                self.target_url,
                headers={"Accept": "application/vnd.api+json"},
            )
            http_status = int(resp.status)
            size_bytes = response_size(resp)
            if http_status != 200:
                status = "blocked_antibot" if is_antibot_challenge(http_status, response_text(resp)) else "error"
                return ScrapeResult(
                    telemetry=SourceTelemetry(
                        source_id=self.source_id,
                        source_name=self.source_name,
                        category=self.category,
                        target_url=self.target_url,
                        fetcher_mode=self.fetcher_mode,
                        status=status,  # type: ignore[arg-type]
                        http_status=http_status,
                        latency_ms=latency_ms,
                        payload_bytes=size_bytes,
                        notes=f"Kitsu API returned HTTP {http_status}.",
                        retrieved_at_utc=retrieved_at,
                    )
                )

            payload = resp.json()
            assertions, quarantined, input_count = parse_kitsu_json(
                payload, retrieved_at=retrieved_at
            )
            telemetry = SourceTelemetry(
                source_id=self.source_id,
                source_name=self.source_name,
                category=self.category,
                target_url=self.target_url,
                fetcher_mode=self.fetcher_mode,
                status="live_partial" if quarantined else "live",
                http_status=http_status,
                latency_ms=latency_ms,
                payload_bytes=size_bytes,
                input_records=input_count,
                accepted_records=len(assertions),
                quarantined_records=len(quarantined),
                skipped_records=max(0, input_count - len(assertions) - len(quarantined)),
                notes="Fetched top 20 anime sorted by averageRating with included categories.",
                retrieved_at_utc=retrieved_at,
                metadata={"endpoint_type": "json_api", "included_count": len(payload.get("included") or [])},
            )
            return ScrapeResult(telemetry=telemetry, assertions=assertions, quarantined=quarantined)
        except Exception as exc:
            return self._error_result(exc, retrieved_at=retrieved_at)
