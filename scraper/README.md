# AniGraph Scrapling Scraper & 2-Page Analytics Dashboard

A Scrapling-powered multi-source anime scraper, entity-reconciliation pipeline, and self-contained **2-page interactive dashboard** aligned with [`DATA-CONTRACT.md`](../DATA-CONTRACT.md).

## Sources covered

| Source | Adapter | Strategy | Output |
|---|---|---|---|
| **MyAnimeList** | `scraper/sources/myanimelist.py` | Scrapling `Fetcher` + CSS selectors (`tr.ranking-list`), honest fallback to public Jikan v4 mirror if blocked | Top 25 rankings, scores, members, format |
| **Anime News Network** | `scraper/sources/animenewsnetwork.py` | Scrapling `Fetcher` + HTML table/feed CSS selectors | Top 30 Bayesian ratings + latest 12 news headlines |
| **Kitsu** | `scraper/sources/kitsu.py` | Scrapling `Fetcher` + JSON:API (`include=categories`) | Top 20 anime, aliases, categories |
| **AniList** | `scraper/sources/anilist.py` | Scrapling `Fetcher.post` + public GraphQL | Top 25 + 15 trending (deduplicated), studios, genres |
| **AniGraph (`anigraph.xyz`)** | `scraper/sources/anigraph.py` | Scrapling `Fetcher` + SSR HTML metadata probe | Tech stack signals, OG/meta tags, SSR listings if present |
| **KissAnime (Archived)** | `scraper/sources/kissanime.py` | Scrapling `Fetcher` + Wikipedia REST summary API | Verified archival status (2020-08-14 shutdown); no clone scraping |

## Setup

```bash
python3 -m venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

## Usage

```bash
# Scrape all 6 sources, write data/ snapshot & manifest, build dashboard/index.html
.venv/bin/python -m scraper.cli run

# Rebuild dashboard from saved snapshot (standalone or artifact mode)
.venv/bin/python -m scraper.cli build-dashboard --mode standalone --out dashboard/index.html

# Print telemetry and top 10 consensus anime
.venv/bin/python -m scraper.cli summary
```

## Testing

```bash
.venv/bin/pytest -v
```

## Outputs

- `data/raw/<source_id>.json` — per-source telemetry, raw assertions, news, and quarantined records
- `data/latest_snapshot.json` — canonical reconciled anime + pre-computed analytics
- `data/manifest.json` — schema version, accounting check, SHA-256 checksums
- `dashboard/index.html` — self-contained 2-page interactive HTML dashboard (`Page 1: Analytics` | `Page 2: Telemetry & Inspector`)

## Compliance & safety boundaries

- No CAPTCHA solving, Cloudflare bypasses (`solve_cloudflare` is never enabled), or anti-bot circumvention.
- Unofficial KissAnime clone/piracy domains are explicitly never scraped.
- Every `SourceAssertion` retains its source URL, retrieval timestamp, raw score/scale, and provenance link before canonical merging.
