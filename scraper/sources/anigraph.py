"""AniGraph (anigraph.xyz) SSR discovery probe using Scrapling."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urljoin

from scrapling.parser import Selector

from scraper.models import QuarantinedRecord, SourceAssertion, SourceTelemetry
from scraper.sources.base import (
    BaseSourceScraper,
    ScrapeResult,
    is_antibot_challenge,
    response_size,
    response_text,
    utc_now_iso,
)

ANIGRAPH_URL = "https://anigraph.xyz/"

_ANIME_PATH_RE = re.compile(r"^/(?:anime|title|shows?)/([A-Za-z0-9_-]+)/?$")


def inspect_anigraph_html(
    html: str,
    *,
    retrieved_at: str,
    base_url: str = ANIGRAPH_URL,
) -> tuple[list[SourceAssertion], list[QuarantinedRecord], dict[str, Any]]:
    """Inspect AniGraph SSR HTML for metadata, tech stack signals, and any embedded anime links."""
    selector = Selector(html)

    page_title = " ".join((selector.css("title::text").get() or "").split())
    meta_desc = (selector.css("meta[name='description']").first.attrib.get("content") or "").strip() if selector.css("meta[name='description']").first else ""
    og_title = (selector.css("meta[property='og:title']").first.attrib.get("content") or "").strip() if selector.css("meta[property='og:title']").first else ""
    og_desc = (selector.css("meta[property='og:description']").first.attrib.get("content") or "").strip() if selector.css("meta[property='og:description']").first else ""
    og_image = (selector.css("meta[property='og:image']").first.attrib.get("content") or "").strip() if selector.css("meta[property='og:image']").first else ""
    canonical = (selector.css("link[rel='canonical']").first.attrib.get("href") or "").strip() if selector.css("link[rel='canonical']").first else ""

    scripts = [
        (s.attrib.get("src") or "").strip()
        for s in selector.css("script[src]")
        if (s.attrib.get("src") or "").strip()
    ]
    json_ld_blocks = [
        (s.text or "").strip()
        for s in selector.css("script[type='application/ld+json']")
        if (s.text or "").strip()
    ]
    has_next_data = selector.css("script#__NEXT_DATA__").first is not None
    has_nuxt = "__NUXT__" in html or "/_nuxt/" in html
    has_vite_react = any("assets/" in s or "vite" in s.lower() for s in scripts) or '<div id="root">' in html

    tech_signals: list[str] = []
    if has_next_data or "/_next/" in html:
        tech_signals.append("Next.js")
    if has_nuxt:
        tech_signals.append("Nuxt / Vue")
    if has_vite_react:
        tech_signals.append("Vite / React SPA")
    if selector.css("div#app").first is not None:
        tech_signals.append("#app mount root")
    if json_ld_blocks:
        tech_signals.append(f"JSON-LD ({len(json_ld_blocks)})")
    if not tech_signals:
        tech_signals.append("Static/Custom HTML")

    assertions: list[SourceAssertion] = []
    quarantined: list[QuarantinedRecord] = []
    seen_ids: set[str] = set()

    # Check JSON-LD for anime items if present
    for block in json_ld_blocks:
        try:
            parsed = json.loads(block)
            candidates = parsed if isinstance(parsed, list) else [parsed]
            for obj in candidates:
                if not isinstance(obj, dict):
                    continue
                if obj.get("@type") in ("TVSeries", "Movie", "CreativeWorkSeries") and obj.get("name"):
                    name = str(obj["name"]).strip()
                    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "ld-item"
                    if slug in seen_ids:
                        continue
                    seen_ids.add(slug)
                    assertions.append(
                        SourceAssertion(
                            source_id="anigraph",
                            source_name="AniGraph",
                            source_record_id=slug,
                            source_url=str(obj.get("url") or base_url),
                            retrieved_at_utc=retrieved_at,
                            raw_title=name,
                            media_type="MOVIE" if obj.get("@type") == "Movie" else "TV",
                            extra={"extracted_via": "json_ld"},
                        )
                    )
        except Exception as exc:
            quarantined.append(
                QuarantinedRecord(
                    source_id="anigraph",
                    reason=f"Invalid JSON-LD block: {exc}",
                    raw_preview=block[:160],
                )
            )

    # Check SSR anchor links pointing to anime detail routes
    for link in selector.css("a[href]"):
        href = (link.attrib.get("href") or "").strip()
        m = _ANIME_PATH_RE.match(href)
        if not m:
            continue
        rid = m.group(1)
        if rid in seen_ids:
            continue
        label = " ".join((link.get_all_text() or "").split())
        if not label or len(label) > 120:
            continue
        seen_ids.add(rid)
        assertions.append(
            SourceAssertion(
                source_id="anigraph",
                source_name="AniGraph",
                source_record_id=rid,
                source_url=urljoin(base_url, href),
                retrieved_at_utc=retrieved_at,
                raw_title=label,
                extra={"extracted_via": "ssr_anchor"},
            )
        )

    metadata: dict[str, Any] = {
        "page_title": page_title or None,
        "meta_description": meta_desc or None,
        "og_title": og_title or None,
        "og_description": og_desc or None,
        "og_image": og_image or None,
        "canonical_url": canonical or None,
        "script_bundles_count": len(scripts),
        "script_bundles_sample": scripts[:6],
        "json_ld_count": len(json_ld_blocks),
        "tech_signals": tech_signals,
        "html_length": len(html),
        "ssr_anime_links_found": len(assertions),
    }
    return assertions, quarantined, metadata


class AniGraphScraper(BaseSourceScraper):
    """Probe anigraph.xyz SSR HTML and extract metadata/listings when available."""

    source_id = "anigraph"
    source_name = "AniGraph (anigraph.xyz)"
    category = "discovery_probe"
    target_url = ANIGRAPH_URL
    fetcher_mode = "Scrapling Fetcher + SSR HTML Probe"

    def scrape(self) -> ScrapeResult:
        retrieved_at = utc_now_iso()
        try:
            resp, latency_ms = self._get(self.target_url)
            http_status = int(resp.status)
            size_bytes = response_size(resp)
            html = response_text(resp)

            if is_antibot_challenge(http_status, html):
                return ScrapeResult(
                    telemetry=SourceTelemetry(
                        source_id=self.source_id,
                        source_name=self.source_name,
                        category=self.category,
                        target_url=self.target_url,
                        fetcher_mode=self.fetcher_mode,
                        status="blocked_antibot",
                        http_status=http_status,
                        latency_ms=latency_ms,
                        payload_bytes=size_bytes,
                        notes=f"anigraph.xyz returned HTTP {http_status} or an anti-bot challenge; not bypassed.",
                        retrieved_at_utc=retrieved_at,
                    ),
                    raw_html_preview=html[:600],
                )

            if http_status != 200:
                return ScrapeResult(
                    telemetry=SourceTelemetry(
                        source_id=self.source_id,
                        source_name=self.source_name,
                        category=self.category,
                        target_url=self.target_url,
                        fetcher_mode=self.fetcher_mode,
                        status="error",
                        http_status=http_status,
                        latency_ms=latency_ms,
                        payload_bytes=size_bytes,
                        notes=f"anigraph.xyz returned HTTP {http_status}.",
                        retrieved_at_utc=retrieved_at,
                    )
                )

            assertions, quarantined, meta = inspect_anigraph_html(
                html, retrieved_at=retrieved_at, base_url=self.target_url
            )
            input_count = len(assertions) + len(quarantined)

            if assertions:
                status = "live"
                notes = f"Extracted {len(assertions)} anime entries from anigraph.xyz SSR HTML."
            else:
                status = "spa_shell"
                tech = ", ".join(meta.get("tech_signals") or ["Unknown"])
                notes = (
                    f"Reached anigraph.xyz (HTTP 200, {size_bytes:,} B). "
                    f"Site serves a client-rendered SPA shell ({tech}) with no SSR anime listing rows; "
                    f"metadata and bundle signals captured honestly."
                )

            telemetry = SourceTelemetry(
                source_id=self.source_id,
                source_name=self.source_name,
                category=self.category,
                target_url=self.target_url,
                fetcher_mode=self.fetcher_mode,
                status=status,  # type: ignore[arg-type]
                http_status=http_status,
                latency_ms=latency_ms,
                payload_bytes=size_bytes,
                input_records=input_count,
                accepted_records=len(assertions),
                quarantined_records=len(quarantined),
                skipped_records=0,
                notes=notes,
                retrieved_at_utc=retrieved_at,
                metadata=meta,
            )
            return ScrapeResult(
                telemetry=telemetry,
                assertions=assertions,
                quarantined=quarantined,
                raw_html_preview=html[:600],
            )
        except Exception as exc:
            return self._error_result(exc, retrieved_at=retrieved_at)
