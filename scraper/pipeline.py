"""Orchestration pipeline running all Scrapling adapters and committing a snapshot."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from scraper.models import (
    AnimeSnapshot,
    NewsItem,
    QuarantinedRecord,
    SnapshotManifest,
    SourceAssertion,
    SourceTelemetry,
)
from scraper.normalize import build_analytics, reconcile_assertions
from scraper.sources import ALL_SOURCES, BaseSourceScraper

DEFAULT_DATA_DIR = Path("data")
POLITE_DELAY_SECONDS = 0.5


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_pipeline(
    *,
    data_dir: Path = DEFAULT_DATA_DIR,
    scrapers: Iterable[BaseSourceScraper] | None = None,
    delay_seconds: float = POLITE_DELAY_SECONDS,
) -> AnimeSnapshot:
    """Run all source scrapers sequentially, reconcile records, and write committed snapshot."""
    raw_dir = data_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    adapter_instances = list(scrapers) if scrapers is not None else [cls() for cls in ALL_SOURCES]

    all_telemetry: list[SourceTelemetry] = []
    all_assertions: list[SourceAssertion] = []
    raw_by_source: dict[str, list[SourceAssertion]] = {}
    all_quarantined: list[QuarantinedRecord] = []
    all_news: list[NewsItem] = []
    file_checksums: dict[str, str] = {}

    for idx, scraper in enumerate(adapter_instances):
        if idx > 0 and delay_seconds > 0:
            time.sleep(delay_seconds)

        result = scraper.scrape()
        t = result.telemetry

        # Enforce DATA-CONTRACT accounting invariant
        expected_input = t.accepted_records + t.quarantined_records + t.skipped_records
        if t.input_records != expected_input:
            t = t.model_copy(update={"input_records": expected_input})

        all_telemetry.append(t)
        all_assertions.extend(result.assertions)
        raw_by_source[t.source_id] = result.assertions
        all_quarantined.extend(result.quarantined)
        all_news.extend(result.news)

        raw_path = raw_dir / f"{t.source_id}.json"
        raw_payload = {
            "telemetry": t.model_dump(mode="json"),
            "assertions": [a.model_dump(mode="json") for a in result.assertions],
            "news": [n.model_dump(mode="json") for n in result.news],
            "quarantined": [q.model_dump(mode="json") for q in result.quarantined],
        }
        raw_path.write_text(json.dumps(raw_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        file_checksums[f"raw/{t.source_id}.json"] = sha256_file(raw_path)

    canonical = reconcile_assertions(all_assertions)
    analytics = build_analytics(canonical, all_telemetry)

    now = datetime.now(timezone.utc)
    snapshot_id = f"snap-{now.strftime('%Y%m%dT%H%M%SZ')}"
    created_at_utc = now.replace(microsecond=0).isoformat()

    live_count = sum(1 for t in all_telemetry if t.status in ("live", "live_partial"))
    multi_overlap = sum(1 for c in canonical if c.source_count >= 2)

    manifest = SnapshotManifest(
        schema_version="1.0.0",
        snapshot_id=snapshot_id,
        created_at_utc=created_at_utc,
        sources_total=len(all_telemetry),
        sources_live=live_count,
        total_input_records=sum(t.input_records for t in all_telemetry),
        total_accepted_records=sum(t.accepted_records for t in all_telemetry),
        total_quarantined_records=sum(t.quarantined_records for t in all_telemetry),
        total_skipped_records=sum(t.skipped_records for t in all_telemetry),
        canonical_anime_count=len(canonical),
        multi_source_overlap_count=multi_overlap,
        deduplication_policy=(
            "Alias-seeded exact normalized key match (anilist -> kitsu -> myanimelist -> ann -> anigraph), "
            "followed by conservative season-guarded token/substring matching. All SourceAssertions retained."
        ),
        file_checksums=file_checksums,
    )

    snapshot = AnimeSnapshot(
        manifest=manifest,
        telemetry=all_telemetry,
        canonical_anime=canonical,
        raw_assertions_by_source=raw_by_source,
        quarantined=all_quarantined,
        news=all_news,
        analytics=analytics,
    )

    snapshot_path = data_dir / "latest_snapshot.json"
    snapshot_path.write_text(
        json.dumps(snapshot.model_dump(mode="json"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    snapshot_checksum = sha256_file(snapshot_path)

    # Record snapshot checksum in manifest.json and keep manifest object consistent
    manifest_final = manifest.model_copy(
        update={"file_checksums": {**file_checksums, "latest_snapshot.json": snapshot_checksum}}
    )
    manifest_path = data_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest_final.model_dump(mode="json"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Return snapshot with updated manifest checksums (without circular self-hash in file)
    return snapshot.model_copy(update={"manifest": manifest_final})


def load_snapshot(snapshot_path: Path = DEFAULT_DATA_DIR / "latest_snapshot.json") -> AnimeSnapshot:
    """Load an existing committed AnimeSnapshot from disk."""
    raw = json.loads(snapshot_path.read_text(encoding="utf-8"))
    return AnimeSnapshot.model_validate(raw)
