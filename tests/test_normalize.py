"""Unit tests for title normalization, cross-source reconciliation, and analytics."""

from __future__ import annotations

from scraper.models import SourceAssertion, SourceTelemetry
from scraper.normalize import (
    build_analytics,
    normalize_score,
    normalize_title_key,
    reconcile_assertions,
)

TS = "2026-12-26T12:00:00+00:00"


def test_normalize_score_scales():
    assert normalize_score(9.3, "0-10") == 93.0
    assert normalize_score(88.5, "0-100") == 88.5
    assert normalize_score(4.5, "0-5") == 90.0
    assert normalize_score(105.0, "0-100") == 100.0
    assert normalize_score(None, "0-10") is None


def test_normalize_title_key_strips_format_and_punctuation():
    assert normalize_title_key("Frieren: Beyond Journey’s End (TV)") == "frieren beyond journeys end"
    assert normalize_title_key("Fullmetal Alchemist: Brotherhood") == "fullmetal alchemist brotherhood"


def test_reconcile_merges_romaji_and_english_aliases_without_colliding_seasons():
    assertions = [
        SourceAssertion(
            source_id="anilist",
            source_name="AniList",
            source_record_id="154587",
            source_url="https://anilist.co/anime/154587",
            retrieved_at_utc=TS,
            raw_title="Frieren: Beyond Journey's End",
            aliases=["Sousou no Frieren", "葬送のフリーレン"],
            raw_score=91,
            score_scale="0-100",
            rank=1,
            popularity_count=350000,
            media_type="TV",
            release_year=2023,
            genres=["Adventure", "Fantasy"],
            studios=["MADHOUSE"],
        ),
        SourceAssertion(
            source_id="myanimelist",
            source_name="MyAnimeList",
            source_record_id="52991",
            source_url="https://myanimelist.net/anime/52991",
            retrieved_at_utc=TS,
            raw_title="Sousou no Frieren",
            aliases=[],
            raw_score=9.31,
            score_scale="0-10",
            rank=1,
            popularity_count=1200000,
            media_type="TV",
            release_year=2023,
        ),
        SourceAssertion(
            source_id="ann",
            source_name="Anime News Network",
            source_record_id="27112",
            source_url="https://www.animenewsnetwork.com/encyclopedia/anime.php?id=27112",
            retrieved_at_utc=TS,
            raw_title="Frieren: Beyond Journey's End (TV)",
            aliases=[],
            raw_score=8.90,
            score_scale="0-10",
            rank=3,
            popularity_count=4500,
            media_type="TV",
        ),
        # Distinct Season 2 entry must NOT merge with Season 1
        SourceAssertion(
            source_id="anilist",
            source_name="AniList",
            source_record_id="99901",
            source_url="https://anilist.co/anime/99901",
            retrieved_at_utc=TS,
            raw_title="Attack on Titan Season 1",
            raw_score=85,
            score_scale="0-100",
            media_type="TV",
        ),
        SourceAssertion(
            source_id="kitsu",
            source_name="Kitsu",
            source_record_id="88802",
            source_url="https://kitsu.io/anime/88802",
            retrieved_at_utc=TS,
            raw_title="Attack on Titan Season 2",
            raw_score=86,
            score_scale="0-100",
            media_type="TV",
        ),
    ]

    canonical = reconcile_assertions(assertions)
    assert len(canonical) == 3

    frieren = next(c for c in canonical if "Frieren" in c.canonical_title)
    assert frieren.source_count == 3
    assert set(frieren.sources) == {"anilist", "myanimelist", "ann"}
    assert frieren.consensus_score == round((91.0 + 93.1 + 89.0) / 3, 2)
    assert frieren.score_spread == round(93.1 - 89.0, 2)
    assert len(frieren.assertions) == 3

    telemetry = [
        SourceTelemetry(
            source_id="anilist",
            source_name="AniList",
            category="analytics_graphql",
            target_url="https://graphql.anilist.co",
            fetcher_mode="GraphQL",
            status="live",
            http_status=200,
            latency_ms=120.0,
            payload_bytes=5000,
            input_records=2,
            accepted_records=2,
            retrieved_at_utc=TS,
        )
    ]
    analytics = build_analytics(canonical, telemetry)
    assert analytics.kpis["canonical_count"] == 3
    assert analytics.kpis["multi_source_count"] == 1
    assert analytics.kpis["top_studio_name"] == "MADHOUSE"
