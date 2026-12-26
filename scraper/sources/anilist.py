"""AniList public GraphQL analytics adapter fetched via Scrapling Fetcher.post."""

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

ANILIST_GRAPHQL_URL = "https://graphql.anilist.co"

ANILIST_QUERY = """
query ($topPerPage: Int, $trendPerPage: Int) {
  top: Page(page: 1, perPage: $topPerPage) {
    media(type: ANIME, sort: SCORE_DESC) {
      id
      siteUrl
      title {
        romaji
        english
        native
      }
      synonyms
      averageScore
      meanScore
      popularity
      favourites
      format
      episodes
      seasonYear
      status
      genres
      studios(isMain: true) {
        nodes {
          name
        }
      }
    }
  }
  trending: Page(page: 1, perPage: $trendPerPage) {
    media(type: ANIME, sort: TRENDING_DESC) {
      id
      siteUrl
      title {
        romaji
        english
        native
      }
      synonyms
      averageScore
      meanScore
      popularity
      favourites
      format
      episodes
      seasonYear
      status
      genres
      studios(isMain: true) {
        nodes {
          name
        }
      }
    }
  }
}
"""


def parse_anilist_graphql(
    payload: dict[str, Any],
    *,
    retrieved_at: str,
) -> tuple[list[SourceAssertion], list[QuarantinedRecord], int, int]:
    """Parse AniList GraphQL top + trending media payload, deduplicating by ID."""
    data = payload.get("data") or {}
    top_items = ((data.get("top") or {}).get("media")) or []
    trend_items = ((data.get("trending") or {}).get("media")) or []
    raw_combined = [("top_score", i, m) for i, m in enumerate(top_items, start=1)] + [
        ("trending", i, m) for i, m in enumerate(trend_items, start=1)
    ]

    assertions: list[SourceAssertion] = []
    quarantined: list[QuarantinedRecord] = []
    seen_ids: set[str] = set()
    skipped_dupes = 0

    for feed, idx, media in raw_combined:
        try:
            aid = str(media.get("id") or "")
            if not aid:
                raise ValueError("Missing AniList media id")
            if aid in seen_ids:
                skipped_dupes += 1
                continue
            seen_ids.add(aid)

            title_obj = media.get("title") or {}
            english = (title_obj.get("english") or "").strip()
            romaji = (title_obj.get("romaji") or "").strip()
            native = (title_obj.get("native") or "").strip()
            raw_title = english or romaji or native
            if not raw_title:
                raise ValueError("Missing title fields")

            aliases = [
                t
                for t in [english, romaji, native, *(media.get("synonyms") or [])]
                if t and str(t).strip()
            ]
            avg_score = media.get("averageScore")
            raw_score = float(avg_score) if avg_score is not None else None
            studios = [
                n["name"].strip()
                for n in ((media.get("studios") or {}).get("nodes") or [])
                if isinstance(n, dict) and n.get("name")
            ]

            assertions.append(
                SourceAssertion(
                    source_id="anilist",
                    source_name="AniList",
                    source_record_id=aid,
                    source_url=media.get("siteUrl") or f"https://anilist.co/anime/{aid}",
                    retrieved_at_utc=retrieved_at,
                    raw_title=raw_title,
                    aliases=aliases,
                    raw_score=raw_score,
                    score_scale="0-100",
                    normalized_score=normalize_score(raw_score, "0-100"),
                    rank=idx if feed == "top_score" else None,
                    popularity_count=media.get("popularity"),
                    media_type=media.get("format"),
                    episodes=media.get("episodes"),
                    release_year=media.get("seasonYear"),
                    status=media.get("status"),
                    genres=[str(g).strip() for g in (media.get("genres") or []) if g],
                    studios=studios,
                    extra={
                        "mean_score": media.get("meanScore"),
                        "favourites": media.get("favourites"),
                        "feed": feed,
                    },
                )
            )
        except Exception as exc:
            quarantined.append(
                QuarantinedRecord(
                    source_id="anilist",
                    reason=str(exc),
                    raw_preview=str(media)[:180],
                )
            )

    return assertions, quarantined, len(raw_combined), skipped_dupes


class AniListScraper(BaseSourceScraper):
    """Query AniList public GraphQL endpoint for top-rated and trending anime analytics."""

    source_id = "anilist"
    source_name = "AniList"
    category = "analytics_graphql"
    target_url = ANILIST_GRAPHQL_URL
    fetcher_mode = "Scrapling Fetcher + GraphQL POST"

    def scrape(self) -> ScrapeResult:
        retrieved_at = utc_now_iso()
        try:
            resp, latency_ms = self._post_json(
                self.target_url,
                json_body={
                    "query": ANILIST_QUERY,
                    "variables": {"topPerPage": 25, "trendPerPage": 15},
                },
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
                        notes=f"AniList GraphQL returned HTTP {http_status}.",
                        retrieved_at_utc=retrieved_at,
                    )
                )

            payload = resp.json()
            assertions, quarantined, input_count, skipped = parse_anilist_graphql(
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
                skipped_records=skipped,
                notes=f"Queried top 25 (SCORE_DESC) + 15 (TRENDING_DESC); deduplicated {skipped} overlapping entries.",
                retrieved_at_utc=retrieved_at,
                metadata={
                    "endpoint_type": "graphql",
                    "deduplicated_overlap": skipped,
                    "has_errors": bool(payload.get("errors")),
                },
            )
            return ScrapeResult(telemetry=telemetry, assertions=assertions, quarantined=quarantined)
        except Exception as exc:
            return self._error_result(exc, retrieved_at=retrieved_at)
