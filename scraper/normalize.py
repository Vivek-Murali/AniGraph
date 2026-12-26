"""Normalization, cross-source entity reconciliation, and analytics aggregation."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter, defaultdict
from typing import Any

from scraper.models import (
    AnalyticsSummary,
    CanonicalAnime,
    SourceAssertion,
    SourceTelemetry,
)

# Sources with rich alias metadata seed the canonical index first.
ALIAS_SEED_PRIORITY = ("anilist", "kitsu", "myanimelist", "ann", "anigraph")

# Format suffixes commonly appended by encyclopedias (e.g., ANN: "Title (TV)").
_TRAILING_FORMAT_RE = re.compile(
    r"\s*\((?:tv|movie|film|ova|ona|special|oav|tv\s+series|web|music|short)\)\s*$",
    re.IGNORECASE,
)

# Explicit season/part markers used to guard conservative matching against collisions.
_SEASON_MARKER_RE = re.compile(
    r"\b(?:season\s*(\d+)|s(\d+)|(\d+)(?:st|nd|rd|th)\s*season|"
    r"part\s*(\d+)|cour\s*(\d+)|final\s*season)\b",
    re.IGNORECASE,
)

_ROMAN_SUFFIX_RE = re.compile(r"\b(ii|iii|iv|v)\b$", re.IGNORECASE)
_ROMAN_MAP = {"ii": "2", "iii": "3", "iv": "4", "v": "5"}

_STOPWORDS = frozenset({"the", "a", "an", "of", "and", "to", "in", "no", "wa", "ni", "ga"})


def strip_trailing_format(title: str) -> str:
    """Remove trailing format tags such as '(TV)' or '(movie)'."""
    return _TRAILING_FORMAT_RE.sub("", title).strip()


def normalize_title_key(title: str) -> str:
    """Normalize a title string into a stable lowercase alphanumeric lookup key."""
    if not title:
        return ""
    text = unicodedata.normalize("NFKC", title)
    text = strip_trailing_format(text)
    text = text.lower()
    # Normalize common typographic variants
    text = text.replace("&", " and ")
    text = text.replace("×", "x")
    text = re.sub(r"['’`´]", "", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _extract_season_signature(key: str) -> tuple[str, ...]:
    """Extract normalized season/part/sequel markers so distinct seasons don't collide."""
    markers: list[str] = []
    for match in _SEASON_MARKER_RE.finditer(key):
        groups = [g for g in match.groups() if g]
        if groups:
            markers.append(f"s{groups[0]}")
        elif "final" in match.group(0):
            markers.append("final")
    roman = _ROMAN_SUFFIX_RE.search(key)
    if roman:
        markers.append(f"r{_ROMAN_MAP[roman.group(1).lower()]}")
    return tuple(sorted(set(markers)))


def _content_tokens(key: str) -> set[str]:
    return {t for t in key.split() if len(t) >= 2 and t not in _STOPWORDS}


def normalize_score(raw_score: float | None, scale: str = "0-100") -> float | None:
    """Map source-specific rating scales onto a canonical 0-100 scale."""
    if raw_score is None:
        return None
    if scale == "0-10":
        value = raw_score * 10.0
    elif scale == "0-100":
        value = raw_score
    elif scale == "0-5":
        value = raw_score * 20.0
    else:
        value = raw_score
    clamped = max(0.0, min(100.0, float(value)))
    return round(clamped, 2)


def make_anime_id(canonical_title: str, year: int | None = None) -> str:
    """Generate a deterministic slug + short hash identifier for a canonical anime."""
    base_key = normalize_title_key(canonical_title) or "unknown"
    slug = re.sub(r"\s+", "-", base_key)[:44].strip("-")
    digest_input = f"{base_key}|{year or ''}".encode("utf-8")
    short_hash = hashlib.sha1(digest_input).hexdigest()[:8]
    return f"anime-{slug}-{short_hash}"


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        clean = item.strip()
        if not clean:
            continue
        k = clean.lower()
        if k not in seen:
            seen.add(k)
            out.append(clean)
    return out


def _normalize_media_type(media_type: str | None) -> str | None:
    if not media_type:
        return None
    mt = media_type.strip().upper()
    mapping = {
        "TV": "TV",
        "TV SERIES": "TV",
        "MOVIE": "MOVIE",
        "FILM": "MOVIE",
        "OVA": "OVA",
        "OAV": "OVA",
        "ONA": "ONA",
        "WEB": "ONA",
        "SPECIAL": "SPECIAL",
        "TV SPECIAL": "SPECIAL",
        "MUSIC": "MUSIC",
    }
    return mapping.get(mt, mt)


def _find_matching_cluster(
    candidate_keys: list[str],
    alias_to_cluster: dict[str, int],
    cluster_keys: list[set[str]],
    candidate_source: str,
    cluster_sources: list[set[str]],
    candidate_media: str | None,
    cluster_media: list[str | None],
) -> int | None:
    """Find an existing cluster index matching candidate keys conservatively."""
    # 1. Exact normalized alias match (highest confidence)
    for key in candidate_keys:
        if key in alias_to_cluster:
            idx = alias_to_cluster[key]
            # Avoid merging two distinct entries from the exact same source
            if candidate_source not in cluster_sources[idx]:
                return idx

    # 2. Conservative subtitle/variant matching (skip if empty or ambiguous)
    best_idx: int | None = None
    best_score = 0.0
    for key in candidate_keys:
        if len(key) < 8:
            continue
        cand_sig = _extract_season_signature(key)
        cand_tokens = _content_tokens(key)
        if len(cand_tokens) < 2:
            continue

        for idx, existing_set in enumerate(cluster_keys):
            if candidate_source in cluster_sources[idx]:
                continue
            # If both media types are known and clearly incompatible (TV vs MOVIE), skip
            cm = cluster_media[idx]
            if candidate_media and cm and candidate_media != cm:
                continue

            for ex_key in existing_set:
                if len(ex_key) < 8:
                    continue
                if cand_sig != _extract_season_signature(ex_key):
                    continue
                ex_tokens = _content_tokens(ex_key)
                if len(ex_tokens) < 2:
                    continue

                # Substring match when the shorter key has at least 2 content tokens
                # and occupies >= 65% of the longer key's tokens (handles subtitles cleanly)
                shorter, longer = (key, ex_key) if len(key) <= len(ex_key) else (ex_key, key)
                inter = cand_tokens & ex_tokens
                union = cand_tokens | ex_tokens
                jaccard = len(inter) / len(union) if union else 0.0
                containment = len(inter) / min(len(cand_tokens), len(ex_tokens))

                score = 0.0
                if shorter in longer and containment >= 0.99 and len(inter) >= 2 and jaccard >= 0.55:
                    score = 0.85 + 0.15 * jaccard
                elif jaccard >= 0.82 and len(inter) >= 3:
                    score = jaccard

                if score > best_score:
                    best_score = score
                    best_idx = idx

    return best_idx if best_score >= 0.82 else None


def reconcile_assertions(assertions: list[SourceAssertion]) -> list[CanonicalAnime]:
    """Reconcile source assertions into canonical anime clusters while preserving provenance."""
    priority_rank = {sid: i for i, sid in enumerate(ALIAS_SEED_PRIORITY)}
    ordered = sorted(
        assertions,
        key=lambda a: (priority_rank.get(a.source_id, 99), a.rank if a.rank is not None else 999999),
    )

    clusters: list[list[SourceAssertion]] = []
    cluster_keys: list[set[str]] = []
    cluster_sources: list[set[str]] = []
    cluster_media: list[str | None] = []
    alias_to_cluster: dict[str, int] = {}

    for raw_a in ordered:
        # Ensure normalized_score is populated
        norm_score = (
            raw_a.normalized_score
            if raw_a.normalized_score is not None
            else normalize_score(raw_a.raw_score, raw_a.score_scale)
        )
        assertion = raw_a.model_copy(
            update={
                "normalized_score": norm_score,
                "media_type": _normalize_media_type(raw_a.media_type),
            }
        )

        # Deduplicate exact same (source_id, source_record_id) if encountered twice
        all_names = _dedupe_preserve_order([assertion.raw_title, *assertion.aliases])
        cand_keys = [k for k in (normalize_title_key(n) for n in all_names) if k]
        # Deduplicate keys preserving order
        cand_keys = list(dict.fromkeys(cand_keys))

        match_idx = _find_matching_cluster(
            candidate_keys=cand_keys,
            alias_to_cluster=alias_to_cluster,
            cluster_keys=cluster_keys,
            candidate_source=assertion.source_id,
            cluster_sources=cluster_sources,
            candidate_media=assertion.media_type,
            cluster_media=cluster_media,
        )

        if match_idx is None:
            match_idx = len(clusters)
            clusters.append([assertion])
            cluster_keys.append(set(cand_keys))
            cluster_sources.append({assertion.source_id})
            cluster_media.append(assertion.media_type)
        else:
            clusters[match_idx].append(assertion)
            cluster_keys[match_idx].update(cand_keys)
            cluster_sources[match_idx].add(assertion.source_id)
            if cluster_media[match_idx] is None and assertion.media_type is not None:
                cluster_media[match_idx] = assertion.media_type

        for k in cand_keys:
            alias_to_cluster.setdefault(k, match_idx)

    canonical_list: list[CanonicalAnime] = []
    for members in clusters:
        # Prefer human-friendly English/canonical title from MAL, Kitsu, AniList, then ANN
        title_pref = ("myanimelist", "kitsu", "anilist", "ann", "anigraph")
        best_title_member = min(
            members,
            key=lambda m: title_pref.index(m.source_id) if m.source_id in title_pref else 99,
        )
        canonical_title = strip_trailing_format(best_title_member.raw_title)

        all_aliases: list[str] = []
        for m in members:
            all_aliases.append(strip_trailing_format(m.raw_title))
            all_aliases.extend(m.aliases)
        aliases = _dedupe_preserve_order(all_aliases)

        scores = [m.normalized_score for m in members if m.normalized_score is not None]
        consensus_score = round(sum(scores) / len(scores), 2) if scores else None
        score_spread = round(max(scores) - min(scores), 2) if len(scores) >= 2 else None

        ranks = [m.rank for m in members if m.rank is not None]
        best_rank = min(ranks) if ranks else None

        total_popularity = sum(m.popularity_count or 0 for m in members)

        sources = _dedupe_preserve_order([m.source_id for m in members])
        media_types = [m.media_type for m in members if m.media_type]
        media_type = Counter(media_types).most_common(1)[0][0] if media_types else None

        episodes_vals = [m.episodes for m in members if m.episodes]
        episodes = Counter(episodes_vals).most_common(1)[0][0] if episodes_vals else None

        years = [m.release_year for m in members if m.release_year]
        release_year = min(years) if years else None

        genres = _dedupe_preserve_order([g for m in members for g in m.genres])
        studios = _dedupe_preserve_order([s for m in members for s in m.studios])

        anime_id = make_anime_id(canonical_title, release_year)

        canonical_list.append(
            CanonicalAnime(
                anime_id=anime_id,
                canonical_title=canonical_title,
                aliases=aliases,
                consensus_score=consensus_score,
                score_spread=score_spread,
                source_count=len(sources),
                sources=sources,
                best_rank=best_rank,
                total_popularity=total_popularity,
                media_type=media_type,
                episodes=episodes,
                release_year=release_year,
                genres=genres,
                studios=studios,
                assertions=sorted(
                    members,
                    key=lambda m: (priority_rank.get(m.source_id, 99), m.source_id),
                ),
            )
        )

    canonical_list.sort(
        key=lambda c: (
            -c.source_count,
            -(c.consensus_score or 0.0),
            c.best_rank if c.best_rank is not None else 999999,
            c.canonical_title.lower(),
        )
    )
    return canonical_list


def build_analytics(
    canonical: list[CanonicalAnime],
    telemetry: list[SourceTelemetry],
) -> AnalyticsSummary:
    """Compute dashboard KPIs, charts, overlap matrix, and rankings."""
    multi_source = [c for c in canonical if c.source_count >= 2]

    top_consensus_pool = sorted(
        multi_source if len(multi_source) >= 8 else canonical,
        key=lambda c: (-(c.source_count), -(c.consensus_score or 0.0), -c.total_popularity),
    )[:15]
    top_consensus = [
        {
            "anime_id": c.anime_id,
            "title": c.canonical_title,
            "consensus_score": c.consensus_score,
            "score_spread": c.score_spread,
            "source_count": c.source_count,
            "sources": c.sources,
            "scores_by_source": {
                a.source_id: a.normalized_score
                for a in c.assertions
                if a.normalized_score is not None
            },
            "media_type": c.media_type,
            "release_year": c.release_year,
        }
        for c in top_consensus_pool
    ]

    divergence_pool = sorted(
        [c for c in multi_source if c.score_spread is not None],
        key=lambda c: (-(c.score_spread or 0.0), -(c.source_count), -(c.consensus_score or 0.0)),
    )[:15]
    biggest_divergences = [
        {
            "anime_id": c.anime_id,
            "title": c.canonical_title,
            "consensus_score": c.consensus_score,
            "score_spread": c.score_spread,
            "source_count": c.source_count,
            "sources": c.sources,
            "scores_by_source": {
                a.source_id: a.normalized_score
                for a in c.assertions
                if a.normalized_score is not None
            },
        }
        for c in divergence_pool
    ]

    # Genre stats
    genre_scores: dict[str, list[float]] = defaultdict(list)
    genre_counts: Counter[str] = Counter()
    for c in canonical:
        for g in c.genres:
            genre_counts[g] += 1
            if c.consensus_score is not None:
                genre_scores[g].append(c.consensus_score)

    genre_stats = [
        {
            "genre": g,
            "count": count,
            "avg_score": round(sum(genre_scores[g]) / len(genre_scores[g]), 2)
            if genre_scores[g]
            else None,
        }
        for g, count in genre_counts.most_common(14)
    ]

    # Studio stats
    studio_entries: dict[str, list[CanonicalAnime]] = defaultdict(list)
    for c in canonical:
        for s in c.studios:
            studio_entries[s].append(c)

    studio_stats_raw = []
    for studio, items in studio_entries.items():
        scores = [i.consensus_score for i in items if i.consensus_score is not None]
        top_item = max(items, key=lambda i: i.consensus_score or 0.0)
        studio_stats_raw.append(
            {
                "studio": studio,
                "count": len(items),
                "avg_score": round(sum(scores) / len(scores), 2) if scores else None,
                "top_title": top_item.canonical_title,
                "top_score": top_item.consensus_score,
            }
        )
    studio_stats_raw.sort(key=lambda s: (-s["count"], -(s["avg_score"] or 0.0), s["studio"]))
    studio_stats = studio_stats_raw[:12]

    # Format breakdown
    format_counter = Counter((c.media_type or "UNKNOWN") for c in canonical)
    format_breakdown = [
        {"format": fmt, "count": cnt}
        for fmt, cnt in format_counter.most_common()
    ]

    # Source overlap matrix
    active_sources = ["myanimelist", "kitsu", "anilist", "ann", "anigraph"]
    present_sources = [s for s in active_sources if any(s in c.sources for c in canonical)]
    overlap: dict[str, dict[str, int]] = {
        s1: {s2: 0 for s2 in present_sources} for s1 in present_sources
    }
    for c in canonical:
        c_sources = [s for s in c.sources if s in present_sources]
        for s1 in c_sources:
            for s2 in c_sources:
                overlap[s1][s2] += 1

    # Score distribution buckets (0-100 scale)
    bucket_defs = [
        ("90–100", 90.0, 100.01),
        ("85–89.9", 85.0, 90.0),
        ("80–84.9", 80.0, 85.0),
        ("75–79.9", 75.0, 80.0),
        ("< 75", 0.0, 75.0),
    ]
    buckets: list[dict[str, Any]] = []
    for label, lo, hi in bucket_defs:
        cnt = sum(
            1
            for c in canonical
            if c.consensus_score is not None and lo <= c.consensus_score < hi
        )
        buckets.append({"bucket": label, "count": cnt})

    # KPI summary
    live_telemetry = [t for t in telemetry if t.status in ("live", "live_partial")]
    avg_latency = (
        round(sum(t.latency_ms for t in telemetry if t.latency_ms > 0) / max(1, sum(1 for t in telemetry if t.latency_ms > 0)), 1)
        if telemetry
        else 0.0
    )
    leader = (
        max(
            multi_source if multi_source else canonical,
            key=lambda c: (c.source_count, c.consensus_score or 0.0),
        )
        if canonical
        else None
    )
    top_studio = studio_stats[0] if studio_stats else None
    top_genre = genre_stats[0] if genre_stats else None
    avg_spread = (
        round(
            sum(c.score_spread for c in multi_source if c.score_spread is not None)
            / max(1, sum(1 for c in multi_source if c.score_spread is not None)),
            2,
        )
        if multi_source
        else 0.0
    )

    kpis = {
        "canonical_count": len(canonical),
        "multi_source_count": len(multi_source),
        "live_sources": len(live_telemetry),
        "total_sources": len(telemetry),
        "avg_latency_ms": avg_latency,
        "avg_score_spread": avg_spread,
        "consensus_leader_title": leader.canonical_title if leader else "—",
        "consensus_leader_score": leader.consensus_score if leader else None,
        "consensus_leader_sources": leader.source_count if leader else 0,
        "top_studio_name": top_studio["studio"] if top_studio else "—",
        "top_studio_count": top_studio["count"] if top_studio else 0,
        "top_genre_name": top_genre["genre"] if top_genre else "—",
        "top_genre_count": top_genre["count"] if top_genre else 0,
        "total_assertions": sum(t.accepted_records for t in telemetry),
    }

    return AnalyticsSummary(
        top_consensus=top_consensus,
        biggest_divergences=biggest_divergences,
        genre_stats=genre_stats,
        studio_stats=studio_stats,
        format_breakdown=format_breakdown,
        source_overlap_matrix=overlap,
        score_distribution_buckets=buckets,
        kpis=kpis,
    )
