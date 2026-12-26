"""Command-line interface for the AniGraph Scrapling scraper and dashboard."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from scraper.dashboard_builder import write_dashboard_file
from scraper.pipeline import DEFAULT_DATA_DIR, load_snapshot, run_pipeline

DEFAULT_DASHBOARD_PATH = Path("dashboard/index.html")


def _print_summary(snapshot) -> None:
    m = snapshot.manifest
    print(f"Snapshot: {m.snapshot_id} (schema v{m.schema_version})")
    print(f"Created:  {m.created_at_utc}")
    print(
        f"Sources:  {m.sources_live}/{m.sources_total} live | "
        f"Records: {m.total_input_records} = {m.total_accepted_records} accepted "
        f"+ {m.total_quarantined_records} quarantined + {m.total_skipped_records} skipped"
    )
    print(
        f"Canonical anime: {m.canonical_anime_count} "
        f"({m.multi_source_overlap_count} matched across 2+ sources)"
    )
    print("\n--- Source Telemetry ---")
    for t in snapshot.telemetry:
        print(
            f"  {t.source_id:<12} status={t.status:<16} http={str(t.http_status):<4} "
            f"latency={t.latency_ms:>6.1f}ms  accepted={t.accepted_records:>2}  "
            f"quar={t.quarantined_records:>2}  skip={t.skipped_records:>2}"
        )
    print(f"\nNews headlines extracted: {len(snapshot.news)}")
    print("\n--- Top 10 Consensus Anime ---")
    for i, c in enumerate(snapshot.canonical_anime[:10], start=1):
        srcs = ",".join(c.sources)
        score = f"{c.consensus_score:.2f}" if c.consensus_score is not None else "—"
        spread = f"Δ{c.score_spread:.2f}" if c.score_spread is not None else "—"
        print(f"  {i:>2}. {c.canonical_title[:42]:<42} {score:>6} ({spread:<6}) [{srcs}]")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="anigraph-scrape",
        description="Scrapling-powered multi-source anime scraper and 2-page analytics dashboard",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Scrape all 6 sources, commit snapshot, and build dashboard")
    run_p.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    run_p.add_argument("--out", type=Path, default=DEFAULT_DASHBOARD_PATH)
    run_p.add_argument("--delay", type=float, default=0.5, help="Polite delay between hosts (seconds)")

    build_p = sub.add_parser("build-dashboard", help="Rebuild dashboard HTML from an existing snapshot")
    build_p.add_argument("--snapshot", type=Path, default=DEFAULT_DATA_DIR / "latest_snapshot.json")
    build_p.add_argument("--out", type=Path, default=DEFAULT_DASHBOARD_PATH)
    build_p.add_argument("--mode", choices=("standalone", "artifact"), default="standalone")

    sum_p = sub.add_parser("summary", help="Print telemetry and top consensus summary from snapshot")
    sum_p.add_argument("--snapshot", type=Path, default=DEFAULT_DATA_DIR / "latest_snapshot.json")

    args = parser.parse_args(argv)

    if args.command == "run":
        snapshot = run_pipeline(data_dir=args.data_dir, delay_seconds=args.delay)
        out_path = write_dashboard_file(snapshot, args.out, mode="standalone")
        _print_summary(snapshot)
        print(f"\nDashboard written to: {out_path.resolve()}")
        return 0

    if args.command == "build-dashboard":
        snapshot = load_snapshot(args.snapshot)
        out_path = write_dashboard_file(snapshot, args.out, mode=args.mode)
        print(f"Dashboard ({args.mode}) written to: {out_path.resolve()}")
        return 0

    if args.command == "summary":
        snapshot = load_snapshot(args.snapshot)
        _print_summary(snapshot)
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
