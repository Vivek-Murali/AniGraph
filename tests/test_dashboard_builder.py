"""Unit tests for the 2-page standalone and artifact dashboard HTML builder."""

from __future__ import annotations

import json
import re

from scraper.dashboard_builder import build_dashboard_html
from scraper.models import (
    AnimeSnapshot,
    NewsItem,
    SnapshotManifest,
    SourceAssertion,
    SourceTelemetry,
)
from scraper.normalize import build_analytics, reconcile_assertions

TS = "2026-12-26T12:00:00+00:00"


def _sample_snapshot() -> AnimeSnapshot:
    assertions = [
        SourceAssertion(
            source_id="anilist",
            source_name="AniList",
            source_record_id="1",
            source_url="https://anilist.co/anime/1",
            retrieved_at_utc=TS,
            raw_title="Cowboy Bebop",
            aliases=["Kauboi Bibappu"],
            raw_score=86,
            score_scale="0-100",
            rank=10,
            popularity_count=200000,
            media_type="TV",
            release_year=1998,
            genres=["Action", "Sci-Fi"],
            studios=["Sunrise"],
        ),
        SourceAssertion(
            source_id="myanimelist",
            source_name="MyAnimeList",
            source_record_id="1",
            source_url="https://myanimelist.net/anime/1",
            retrieved_at_utc=TS,
            raw_title="Cowboy Bebop",
            raw_score=8.75,
            score_scale="0-10",
            rank=12,
            popularity_count=1800000,
            media_type="TV",
            release_year=1998,
        ),
    ]
    canonical = reconcile_assertions(assertions)
    telemetry = [
        SourceTelemetry(
            source_id="anilist",
            source_name="AniList",
            category="analytics_graphql",
            target_url="https://graphql.anilist.co",
            fetcher_mode="Scrapling Fetcher + GraphQL POST",
            status="live",
            http_status=200,
            latency_ms=110.0,
            payload_bytes=4096,
            input_records=1,
            accepted_records=1,
            retrieved_at_utc=TS,
        ),
        SourceTelemetry(
            source_id="myanimelist",
            source_name="MyAnimeList",
            category="rankings",
            target_url="https://myanimelist.net/topanime.php",
            fetcher_mode="Scrapling Fetcher + CSS Selector",
            status="live",
            http_status=200,
            latency_ms=240.0,
            payload_bytes=8192,
            input_records=1,
            accepted_records=1,
            retrieved_at_utc=TS,
        ),
    ]
    manifest = SnapshotManifest(
        snapshot_id="snap-test",
        created_at_utc=TS,
        sources_total=2,
        sources_live=2,
        total_input_records=2,
        total_accepted_records=2,
        total_quarantined_records=0,
        total_skipped_records=0,
        canonical_anime_count=len(canonical),
        multi_source_overlap_count=1,
        deduplication_policy="test policy",
        file_checksums={"latest_snapshot.json": "abc123"},
    )
    return AnimeSnapshot(
        manifest=manifest,
        telemetry=telemetry,
        canonical_anime=canonical,
        raw_assertions_by_source={"anilist": [assertions[0]], "myanimelist": [assertions[1]]},
        news=[NewsItem(source_id="ann", title="Test Headline", url="https://www.animenewsnetwork.com/news/1")],
        analytics=build_analytics(canonical, telemetry),
    )


def test_standalone_dashboard_contains_both_pages_and_valid_json():
    html = build_dashboard_html(_sample_snapshot(), mode="standalone")
    assert 'id="page-analytics"' in html
    assert 'id="page-telemetry"' in html
    assert 'data-mode="standalone"' in html
    assert "gstatic.com" not in html

    m = re.search(r'<script id="snapshot-data" type="application/json">(.*?)</script>', html, re.S)
    assert m is not None
    parsed = json.loads(m.group(1))
    assert parsed["manifest"]["snapshot_id"] == "snap-test"
    assert len(parsed["canonical_anime"]) == 1


def test_artifact_dashboard_obeys_generative_ui_constraints():
    html = build_dashboard_html(_sample_snapshot(), mode="artifact")
    assert 'data-mode="artifact"' in html
    assert "https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js" in html
    assert ":root" not in html
    assert 'id="page-analytics"' in html
    assert 'id="page-telemetry"' in html

    # Only the allowlisted gstatic Tailwind script should be external
    external_scripts = re.findall(r'<script[^>]+src="([^"]+)"', html)
    assert external_scripts == ["https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"]
    external_links = re.findall(r'<link[^>]+href="(https?://[^"]+)"', html)
    assert external_links == []
