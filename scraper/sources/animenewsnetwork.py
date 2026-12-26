"""Anime News Network adapter: Bayesian top ratings + frontpage news via Scrapling."""

from __future__ import annotations

import re
from urllib.parse import urljoin

from scrapling.parser import Selector

from scraper.models import NewsItem, QuarantinedRecord, SourceAssertion, SourceTelemetry
from scraper.normalize import normalize_score, strip_trailing_format
from scraper.sources.base import (
    BaseSourceScraper,
    ScrapeResult,
    is_antibot_challenge,
    response_size,
    response_text,
    utc_now_iso,
)

ANN_BASE_URL = "https://www.animenewsnetwork.com/"
ANN_RATINGS_URL = "https://www.animenewsnetwork.com/encyclopedia/ratings-anime.php?top50=best_bayesian"

_ANN_ID_RE = re.compile(r"[?&]id=(\d+)")
_FORMAT_PAREN_RE = re.compile(r"\((TV|movie|OAV|OVA|ONA|special|TV\s+special|film|music)\)\s*$", re.IGNORECASE)
_INT_RE = re.compile(r"[\d,]+")
_FLOAT_RE = re.compile(r"\d+(?:\.\d+)?")


def parse_ann_ratings_html(
    html: str,
    *,
    retrieved_at: str,
    limit: int = 30,
) -> tuple[list[SourceAssertion], list[QuarantinedRecord], int]:
    """Parse ANN encyclopedia Bayesian ratings HTML table via Scrapling Selector."""
    selector = Selector(html)
    # ANN ratings rows live inside table tr containing an encyclopedia/anime.php link
    candidate_rows = selector.css("table tr")
    matched_rows = [
        tr
        for tr in candidate_rows
        if tr.css("a[href*='encyclopedia/anime.php?id=']")
    ]
    selected = matched_rows[:limit]

    assertions: list[SourceAssertion] = []
    quarantined: list[QuarantinedRecord] = []

    for idx, row in enumerate(selected, start=1):
        try:
            link = row.css("a[href*='encyclopedia/anime.php?id=']").first
            if link is None:
                raise ValueError("Missing ANN anime link")

            full_label = " ".join((link.get_all_text() or "").split())
            href = (link.attrib.get("href") or "").strip()
            if not full_label or not href:
                raise ValueError("Empty title or link href")

            media_type: str | None = None
            m_fmt = _FORMAT_PAREN_RE.search(full_label)
            if m_fmt:
                media_type = m_fmt.group(1).upper()
            clean_title = strip_trailing_format(full_label)

            m_id = _ANN_ID_RE.search(href)
            source_record_id = m_id.group(1) if m_id else f"ann-{idx}"

            tds = row.css("td")
            td_texts = [" ".join((td.get_all_text() or "").split()) for td in tds]

            rank = idx
            raw_score: float | None = None
            votes: int | None = None

            # Typical ANN columns: [rank, title, bayesian_rating, num_votes]
            # Parse defensively by inspecting cell contents.
            for c_idx, txt in enumerate(td_texts):
                if c_idx == 0 and re.fullmatch(r"#?\d+\.?", txt):
                    rank = int(re.sub(r"\D", "", txt))
                    continue
                if full_label in txt:
                    continue
                # Score cell typically looks like "9.05" or "8.91 (out of 10)"
                if raw_score is None and re.fullmatch(r"\d(?:\.\d{1,3})?", txt):
                    val = float(txt)
                    if 0.0 <= val <= 10.0:
                        raw_score = val
                        continue
                if votes is None and re.fullmatch(r"[\d,]+", txt):
                    num = int(txt.replace(",", ""))
                    if num >= 10:
                        votes = num

            # Secondary fallback if score wasn't isolated in its own cell
            if raw_score is None:
                for txt in td_texts:
                    if full_label in txt:
                        continue
                    m_flt = _FLOAT_RE.search(txt)
                    if m_flt:
                        val = float(m_flt.group(0))
                        if 1.0 <= val <= 10.0 and "." in m_flt.group(0):
                            raw_score = val
                            break

            if raw_score is None and votes is None:
                raise ValueError(f"Could not parse score/votes from cells: {td_texts}")

            abs_url = urljoin(ANN_BASE_URL, href)
            assertions.append(
                SourceAssertion(
                    source_id="ann",
                    source_name="Anime News Network",
                    source_record_id=source_record_id,
                    source_url=abs_url,
                    retrieved_at_utc=retrieved_at,
                    raw_title=clean_title,
                    aliases=[full_label] if full_label != clean_title else [],
                    raw_score=raw_score,
                    score_scale="0-10",
                    normalized_score=normalize_score(raw_score, "0-10"),
                    rank=rank,
                    popularity_count=votes,
                    media_type=media_type,
                    extra={"raw_label": full_label, "vote_count": votes},
                )
            )
        except Exception as exc:
            quarantined.append(
                QuarantinedRecord(
                    source_id="ann",
                    reason=str(exc),
                    raw_preview=" ".join((row.get_all_text() or "").split())[:180],
                )
            )

    return assertions, quarantined, len(selected)


def parse_ann_news_html(html: str, *, limit: int = 12) -> list[NewsItem]:
    """Extract latest anime industry news headlines from ANN frontpage."""
    selector = Selector(html)
    seen_urls: set[str] = set()
    items: list[NewsItem] = []

    herald_boxes = selector.css(".herald.box")
    if herald_boxes:
        for box in herald_boxes:
            if len(items) >= limit:
                break
            if "news" not in (box.attrib.get("data-topics") or "news").lower() and "anime" not in (box.attrib.get("data-topics") or "").lower():
                continue
            link = box.css("h3 a, .wrap h3 a").first
            if link is None:
                continue
            title = " ".join((link.get_all_text() or "").split())
            href = (link.attrib.get("href") or "").strip()
            if not title or not href:
                continue
            abs_url = urljoin(ANN_BASE_URL, href)
            if abs_url in seen_urls or "/news/" not in abs_url:
                continue
            seen_urls.add(abs_url)

            time_el = box.css("time").first
            published = (
                (time_el.attrib.get("datetime") or time_el.text or "").strip()
                if time_el is not None
                else None
            )
            category_el = box.css(".category").first
            category = " ".join((category_el.get_all_text() or "").split()) if category_el is not None else "news"
            preview_el = box.css(".preview .hook, .preview span.full, .preview").first
            summary = " ".join((preview_el.get_all_text() or "").split())[:220] if preview_el is not None else None

            items.append(
                NewsItem(
                    source_id="ann",
                    title=title,
                    url=abs_url,
                    published_at=published or None,
                    category=category or "news",
                    summary=summary or None,
                )
            )

    # Fallback: scan generic /news/ anchor links if layout classes differ
    if not items:
        for link in selector.css("a[href*='/news/']"):
            if len(items) >= limit:
                break
            title = " ".join((link.get_all_text() or "").split())
            href = (link.attrib.get("href") or "").strip()
            if len(title) < 20 or not href:
                continue
            abs_url = urljoin(ANN_BASE_URL, href)
            if abs_url in seen_urls:
                continue
            seen_urls.add(abs_url)
            items.append(
                NewsItem(
                    source_id="ann",
                    title=title,
                    url=abs_url,
                    category="news",
                )
            )

    return items


class AnimeNewsNetworkScraper(BaseSourceScraper):
    """Scrape Anime News Network Bayesian top ratings and latest news headlines."""

    source_id = "ann"
    source_name = "Anime News Network"
    category = "encyclopedia"
    target_url = ANN_RATINGS_URL
    fetcher_mode = "Scrapling Fetcher + HTML Table/Feed CSS"

    def scrape(self) -> ScrapeResult:
        retrieved_at = utc_now_iso()
        total_latency = 0.0
        total_bytes = 0
        ratings_status: int | None = None
        news_status: int | None = None
        assertions: list[SourceAssertion] = []
        quarantined: list[QuarantinedRecord] = []
        news_items: list[NewsItem] = []
        input_count = 0
        notes_parts: list[str] = []
        preview = ""
        blocked = False

        try:
            r_resp, r_latency = self._get(ANN_RATINGS_URL)
            total_latency += r_latency
            ratings_status = int(r_resp.status)
            total_bytes += response_size(r_resp)
            r_html = response_text(r_resp)
            preview = r_html[:600]

            if ratings_status == 200 and not is_antibot_challenge(ratings_status, r_html):
                assertions, quarantined, input_count = parse_ann_ratings_html(
                    r_html, retrieved_at=retrieved_at, limit=30
                )
                notes_parts.append(f"Ratings table parsed {len(assertions)}/{input_count} anime.")
            elif is_antibot_challenge(ratings_status, r_html):
                blocked = True
                notes_parts.append(f"Ratings page returned HTTP {ratings_status} / anti-bot challenge.")
            else:
                notes_parts.append(f"Ratings page returned HTTP {ratings_status}.")
        except Exception as exc:
            notes_parts.append(f"Ratings fetch error: {type(exc).__name__}: {exc}")

        try:
            n_resp, n_latency = self._get(ANN_BASE_URL)
            total_latency += n_latency
            news_status = int(n_resp.status)
            total_bytes += response_size(n_resp)
            n_html = response_text(n_resp)
            if news_status == 200 and not is_antibot_challenge(news_status, n_html):
                news_items = parse_ann_news_html(n_html, limit=12)
                notes_parts.append(f"Frontpage feed extracted {len(news_items)} headlines.")
            else:
                notes_parts.append(f"Frontpage feed returned HTTP {news_status}.")
        except Exception as exc:
            notes_parts.append(f"News fetch error: {type(exc).__name__}: {exc}")

        if assertions and news_items:
            status = "live_partial" if quarantined else "live"
        elif assertions or news_items:
            status = "live_partial"
        elif blocked:
            status = "blocked_antibot"
        else:
            status = "error"

        telemetry = SourceTelemetry(
            source_id=self.source_id,
            source_name=self.source_name,
            category=self.category,
            target_url=self.target_url,
            fetcher_mode=self.fetcher_mode,
            status=status,  # type: ignore[arg-type]
            http_status=ratings_status or news_status,
            latency_ms=round(total_latency, 1),
            payload_bytes=total_bytes,
            input_records=input_count,
            accepted_records=len(assertions),
            quarantined_records=len(quarantined),
            skipped_records=max(0, input_count - len(assertions) - len(quarantined)),
            notes=" ".join(notes_parts),
            retrieved_at_utc=retrieved_at,
            metadata={
                "ratings_http_status": ratings_status,
                "news_http_status": news_status,
                "news_count": len(news_items),
                "news_url": ANN_BASE_URL,
            },
        )
        return ScrapeResult(
            telemetry=telemetry,
            assertions=assertions,
            news=news_items,
            quarantined=quarantined,
            raw_html_preview=preview,
        )
