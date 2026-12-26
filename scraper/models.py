"""Pydantic v2 data contract models aligned with AniGraph DATA-CONTRACT.md."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

SourceCategory = Literal[
    "rankings",
    "encyclopedia",
    "api_catalog",
    "analytics_graphql",
    "discovery_probe",
    "archived_reference",
]

SourceStatus = Literal[
    "live",
    "live_partial",
    "spa_shell",
    "defunct_archived",
    "blocked_antibot",
    "error",
]


class SourceAssertion(BaseModel):
    """Raw source-scoped assertion preserving provenance before canonical resolution."""

    source_id: str
    source_name: str
    source_record_id: str
    source_url: str
    retrieved_at_utc: str
    raw_title: str
    aliases: list[str] = Field(default_factory=list)
    raw_score: float | None = None
    score_scale: str = "0-100"
    normalized_score: float | None = None
    rank: int | None = None
    popularity_count: int | None = None
    media_type: str | None = None
    episodes: int | None = None
    release_year: int | None = None
    status: str | None = None
    genres: list[str] = Field(default_factory=list)
    studios: list[str] = Field(default_factory=list)
    synopsis: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class CanonicalAnime(BaseModel):
    """Resolved cross-source anime record keeping all underlying source assertions."""

    anime_id: str
    canonical_title: str
    aliases: list[str] = Field(default_factory=list)
    consensus_score: float | None = None
    score_spread: float | None = None
    source_count: int = 0
    sources: list[str] = Field(default_factory=list)
    best_rank: int | None = None
    total_popularity: int = 0
    media_type: str | None = None
    episodes: int | None = None
    release_year: int | None = None
    genres: list[str] = Field(default_factory=list)
    studios: list[str] = Field(default_factory=list)
    assertions: list[SourceAssertion] = Field(default_factory=list)


class NewsItem(BaseModel):
    """Industry news headline scraped from a permitted public feed."""

    source_id: str
    title: str
    url: str
    published_at: str | None = None
    category: str | None = None
    summary: str | None = None


class QuarantinedRecord(BaseModel):
    """Malformed or unparseable source record retained for auditability."""

    source_id: str
    reason: str
    raw_preview: str


class SourceTelemetry(BaseModel):
    """Execution telemetry and reconciliation counts for one source adapter."""

    source_id: str
    source_name: str
    category: SourceCategory
    target_url: str
    fetcher_mode: str
    status: SourceStatus
    http_status: int | None = None
    latency_ms: float = 0.0
    payload_bytes: int = 0
    input_records: int = 0
    accepted_records: int = 0
    quarantined_records: int = 0
    skipped_records: int = 0
    notes: str = ""
    retrieved_at_utc: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class SnapshotManifest(BaseModel):
    """Committed snapshot manifest per AniGraph DATA-CONTRACT.md."""

    schema_version: str = "1.0.0"
    snapshot_id: str
    created_at_utc: str
    sources_total: int
    sources_live: int
    total_input_records: int
    total_accepted_records: int
    total_quarantined_records: int
    total_skipped_records: int
    canonical_anime_count: int
    multi_source_overlap_count: int
    deduplication_policy: str
    file_checksums: dict[str, str] = Field(default_factory=dict)


class AnalyticsSummary(BaseModel):
    """Pre-computed dashboard aggregates derived from canonical records."""

    top_consensus: list[dict[str, Any]] = Field(default_factory=list)
    biggest_divergences: list[dict[str, Any]] = Field(default_factory=list)
    genre_stats: list[dict[str, Any]] = Field(default_factory=list)
    studio_stats: list[dict[str, Any]] = Field(default_factory=list)
    format_breakdown: list[dict[str, Any]] = Field(default_factory=list)
    source_overlap_matrix: dict[str, dict[str, int]] = Field(default_factory=dict)
    score_distribution_buckets: list[dict[str, Any]] = Field(default_factory=list)
    kpis: dict[str, Any] = Field(default_factory=dict)


class AnimeSnapshot(BaseModel):
    """Complete committed snapshot consumed by the dashboard and CLI."""

    manifest: SnapshotManifest
    telemetry: list[SourceTelemetry] = Field(default_factory=list)
    canonical_anime: list[CanonicalAnime] = Field(default_factory=list)
    raw_assertions_by_source: dict[str, list[SourceAssertion]] = Field(default_factory=dict)
    quarantined: list[QuarantinedRecord] = Field(default_factory=list)
    news: list[NewsItem] = Field(default_factory=list)
    analytics: AnalyticsSummary = Field(default_factory=AnalyticsSummary)
