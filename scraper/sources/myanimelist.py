"""MyAnimeList Top Anime adapter using Scrapling CSS selectors with Jikan mirror fallback."""

from __future__ import annotations

import re
from typing import Any

from scrapling.parser import Selector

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

MAL_TOP_URL = "https://myanimelist.net/topanime.php"
JIKAN_TOP_URL = "https://api.jikan.moe/v4/top/anime?limit=25"

_MAL_ID_RE = re.compile(r"/anime/(\d+)")
_INFO_TYPE_EP_RE = re.compile(r"([A-Za-z]+)\s*\((\d+|\?)\s*eps?\)")
_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_MEMBERS_RE = re.compile(r"([\d,]+)\s*members", re.IGNORECASE)


def parse_mal_top_html(
    html: str,
    *,
    retrieved_at: str,
    limit: int = 25,
) -> tuple[list[SourceAssertion], list[QuarantinedRecord], int]:
    """Parse MyAnimeList topanime.php HTML via Scrapling Selector."""
    selector = Selector(html)
    rows = selector.css("tr.ranking-list")
    if not rows:
        return [], [], 0

    assertions: list[SourceAssertion] = []
    quarantined: list[QuarantinedRecord] = []
    selected = rows[:limit]

    for idx, row in enumerate(selected, start=1):
        try:
            title_el = row.css(".anime_ranking_h3 a").first
            if title_el is None:
                title_el = row.css(".detail a.hoverinfo_trigger").first
            if title_el is None:
                raise ValueError("Missing title link element")

            raw_title = (title_el.text or "").strip()
            href = (title_el.attrib.get("href") or "").strip()
            if not raw_title or not href:
                raise ValueError("Empty title or URL")

            id_match = _MAL_ID_RE.search(href)
            source_record_id = id_match.group(1) if id_match else f"rank-{idx}"

            rank_text = (row.css(".rank span::text").get() or "").strip()
            rank = int(rank_text) if rank_text.isdigit() else idx

            score_text = (row.css(".score-label::text").get() or "").strip()
            raw_score: float | None = None
            if score_text and score_text.upper() != "N/A":
                try:
                    raw_score = float(score_text)
                except ValueError:
                    raw_score = None

            info_text = " ".join(t.strip() for t in row.css(".information::text").getall() if t.strip())
            media_type: str | None = None
            episodes: int | None = None
            m_type = _INFO_TYPE_EP_RE.search(info_text)
            if m_type:
                media_type = m_type.group(1).upper()
                if m_type.group(2).isdigit():
                    episodes = int(m_type.group(2))

            m_year = _YEAR_RE.search(info_text)
            release_year = int(m_year.group(1)) if m_year else None

            m_mem = _MEMBERS_RE.search(info_text)
            popularity = int(m_mem.group(1).replace(",", "")) if m_mem else None

            assertions.append(
                SourceAssertion(
                    source_id="myanimelist",
                    source_name="MyAnimeList",
                    source_record_id=source_record_id,
                    source_url=href if href.startswith("http") else f"https://myanimelist.net{href}",
                    retrieved_at_utc=retrieved_at,
                    raw_title=raw_title,
                    aliases=[],
                    raw_score=raw_score,
                    score_scale="0-10",
                    normalized_score=normalize_score(raw_score, "0-10"),
                    rank=rank,
                    popularity_count=popularity,
                    media_type=media_type,
                    episodes=episodes,
                    release_year=release_year,
                    extra={"raw_info": info_text},
                )
            )
        except Exception as exc:
            quarantined.append(
                QuarantinedRecord(
                    source_id="myanimelist",
                    reason=str(exc),
                    raw_preview=" ".join((row.get_all_text() or "").split())[:180],
                )
            )

    return assertions, quarantined, len(selected)


def parse_jikan_top_json(
    payload: dict[str, Any],
    *,
    retrieved_at: str,
    limit: int = 25,
) -> tuple[list[SourceAssertion], list[QuarantinedRecord], int]:
    """Parse Jikan v4 public MAL mirror JSON payload."""
    items = payload.get("data") or []
    selected = items[:limit]
    assertions: list[SourceAssertion] = []
    quarantined: list[QuarantinedRecord] = []

    for idx, item in enumerate(selected, start=1):
        try:
            raw_title = (item.get("title") or "").strip()
            if not raw_title:
                raise ValueError("Missing title in Jikan record")
            mal_id = str(item.get("mal_id") or idx)
            aliases = [
                t.strip()
                for t in [
                    item.get("title_english") or "",
                    item.get("title_japanese") or "",
                    *(item.get("title_synonyms") or []),
                ]
                if t and t.strip()
            ]
            raw_score = float(item["score"]) if item.get("score") is not None else None
            genres = [g["name"] for g in (item.get("genres") or []) if g.get("name")]
            studios = [s["name"] for s in (item.get("studios") or []) if s.get("name")]
            year = item.get("year")
            if not year and item.get("aired", {}).get("from"):
                m = _YEAR_RE.search(str(item["aired"]["from"]))
                year = int(m.group(1)) if m else None

            assertions.append(
                SourceAssertion(
                    source_id="myanimelist",
                    source_name="MyAnimeList (via Jikan mirror)",
                    source_record_id=mal_id,
                    source_url=item.get("url") or f"https://myanimelist.net/anime/{mal_id}",
                    retrieved_at_utc=retrieved_at,
                    raw_title=raw_title,
                    aliases=aliases,
                    raw_score=raw_score,
                    score_scale="0-10",
                    normalized_score=normalize_score(raw_score, "0-10"),
                    rank=item.get("rank") or idx,
                    popularity_count=item.get("members"),
                    media_type=item.get("type"),
                    episodes=item.get("episodes"),
                    release_year=int(year) if year else None,
                    status=item.get("status"),
                    genres=genres,
                    studios=studios,
                    synopsis=(item.get("synopsis") or "")[:360] or None,
                    extra={"favorites": item.get("favorites"), "via_mirror": "jikan_v4"},
                )
            )
        except Exception as exc:
            quarantined.append(
                QuarantinedRecord(
                    source_id="myanimelist",
                    reason=str(exc),
                    raw_preview=str(item)[:180],
                )
            )

    return assertions, quarantined, len(selected)


class MyAnimeListScraper(BaseSourceScraper):
    """Scrape MAL Top Anime via Scrapling CSS selectors; fall back to Jikan if blocked."""

    source_id = "myanimelist"
    source_name = "MyAnimeList"
    category = "rankings"
    target_url = MAL_TOP_URL
    fetcher_mode = "Scrapling Fetcher + CSS Selector"

    def scrape(self) -> ScrapeResult:
        retrieved_at = utc_now_iso()
        mal_status: int | None = None
        mal_latency = 0.0
        mal_bytes = 0
        mal_note = ""

        try:
            resp, mal_latency = self._get(MAL_TOP_URL)
            mal_status = int(resp.status)
            mal_bytes = response_size(resp)
            html = response_text(resp)

            if mal_status == 200 and not is_antibot_challenge(mal_status, html):
                assertions, quarantined, input_count = parse_mal_top_html(
                    html, retrieved_at=retrieved_at, limit=25
                )
                if assertions:
                    telemetry = SourceTelemetry(
                        source_id=self.source_id,
                        source_name=self.source_name,
                        category=self.category,
                        target_url=MAL_TOP_URL,
                        fetcher_mode=self.fetcher_mode,
                        status="live",
                        http_status=mal_status,
                        latency_ms=mal_latency,
                        payload_bytes=mal_bytes,
                        input_records=input_count,
                        accepted_records=len(assertions),
                        quarantined_records=len(quarantined),
                        skipped_records=max(0, input_count - len(assertions) - len(quarantined)),
                        notes="Scraped top 25 anime directly from myanimelist.net/topanime.php via Scrapling CSS selectors.",
                        retrieved_at_utc=retrieved_at,
                        metadata={"endpoint_type": "html_ssr", "fallback_used": False},
                    )
                    return ScrapeResult(
                        telemetry=telemetry,
                        assertions=assertions,
                        quarantined=quarantined,
                        raw_html_preview=html[:600],
                    )
                mal_note = f"Direct MAL HTML returned HTTP {mal_status} with 0 matching tr.ranking-list rows."
            else:
                mal_note = f"Direct MAL returned HTTP {mal_status} or anti-bot challenge; fell back to Jikan public mirror."
        except Exception as exc:
            mal_note = f"Direct MAL request failed ({type(exc).__name__}: {exc}); fell back to Jikan public mirror."

        # Fallback to Jikan v4 public MAL mirror (honestly updating target_url and notes)
        try:
            j_resp, j_latency = self._get(
                JIKAN_TOP_URL, headers={"Accept": "application/json"}
            )
            j_status = int(j_resp.status)
            j_bytes = response_size(j_resp)
            if j_status != 200:
                status = "blocked_antibot" if is_antibot_challenge(j_status, response_text(j_resp)) else "error"
                return ScrapeResult(
                    telemetry=SourceTelemetry(
                        source_id=self.source_id,
                        source_name=self.source_name,
                        category=self.category,
                        target_url=JIKAN_TOP_URL,
                        fetcher_mode="Scrapling Fetcher + Jikan REST fallback",
                        status=status,  # type: ignore[arg-type]
                        http_status=j_status,
                        latency_ms=round(mal_latency + j_latency, 1),
                        payload_bytes=j_bytes,
                        notes=f"{mal_note} Jikan fallback also returned HTTP {j_status}.",
                        retrieved_at_utc=retrieved_at,
                        metadata={"fallback_used": True, "primary_http_status": mal_status},
                    )
                )

            payload = j_resp.json()
            assertions, quarantined, input_count = parse_jikan_top_json(
                payload, retrieved_at=retrieved_at, limit=25
            )
            telemetry = SourceTelemetry(
                source_id=self.source_id,
                source_name=self.source_name,
                category=self.category,
                target_url=JIKAN_TOP_URL,
                fetcher_mode="Scrapling Fetcher + Jikan v4 JSON mirror",
                status="live_partial" if quarantined else "live",
                http_status=j_status,
                latency_ms=j_latency,
                payload_bytes=j_bytes,
                input_records=input_count,
                accepted_records=len(assertions),
                quarantined_records=len(quarantined),
                skipped_records=max(0, input_count - len(assertions) - len(quarantined)),
                notes=f"{mal_note} Used public Jikan v4 mirror ({JIKAN_TOP_URL}).",
                retrieved_at_utc=retrieved_at,
                metadata={
                    "endpoint_type": "json_mirror",
                    "fallback_used": True,
                    "primary_url": MAL_TOP_URL,
                    "primary_http_status": mal_status,
                },
            )
            return ScrapeResult(telemetry=telemetry, assertions=assertions, quarantined=quarantined)
        except Exception as exc:
            return self._error_result(exc, retrieved_at=retrieved_at, latency_ms=mal_latency, http_status=mal_status)
