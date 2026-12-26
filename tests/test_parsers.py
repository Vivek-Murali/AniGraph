"""Offline unit tests for all Scrapling source parser functions."""

from __future__ import annotations

from scraper.sources.anilist import parse_anilist_graphql
from scraper.sources.anigraph import inspect_anigraph_html
from scraper.sources.animenewsnetwork import parse_ann_news_html, parse_ann_ratings_html
from scraper.sources.base import is_antibot_challenge
from scraper.sources.kissanime import parse_kissanime_summary
from scraper.sources.kitsu import parse_kitsu_json
from scraper.sources.myanimelist import parse_jikan_top_json, parse_mal_top_html

TS = "2026-12-26T12:00:00+00:00"


def test_parse_mal_top_html_and_quarantine():
    html = """
    <table>
      <tr class="ranking-list">
        <td class="rank"><span class="lightLink top-anime-rank-text rank1">1</span></td>
        <td class="title">
          <div class="detail">
            <h3 class="anime_ranking_h3"><a href="https://myanimelist.net/anime/52991/Sousou_no_Frieren">Sousou no Frieren</a></h3>
            <div class="information di-ib mt4">
              TV (28 eps)<br>Sep 2023 - Mar 2024<br>1,234,567 members
            </div>
          </div>
        </td>
        <td class="score"><span class="text on score-label score-9">9.30</span></td>
      </tr>
      <tr class="ranking-list">
        <td class="rank"><span>2</span></td>
        <td class="title"><div class="detail">Broken row with no link</div></td>
        <td class="score"><span class="score-label">8.90</span></td>
      </tr>
    </table>
    """
    assertions, quarantined, input_count = parse_mal_top_html(html, retrieved_at=TS, limit=10)
    assert input_count == 2
    assert len(assertions) == 1
    assert len(quarantined) == 1
    a = assertions[0]
    assert a.source_record_id == "52991"
    assert a.raw_title == "Sousou no Frieren"
    assert a.normalized_score == 93.0
    assert a.media_type == "TV"
    assert a.episodes == 28
    assert a.release_year == 2023
    assert a.popularity_count == 1234567


def test_parse_jikan_top_json():
    payload = {
        "data": [
            {
                "mal_id": 5114,
                "url": "https://myanimelist.net/anime/5114/Fullmetal_Alchemist__Brotherhood",
                "title": "Fullmetal Alchemist: Brotherhood",
                "title_english": "Fullmetal Alchemist: Brotherhood",
                "title_japanese": "鋼の錬金術師 FULLMETAL ALCHEMIST",
                "score": 9.10,
                "rank": 2,
                "members": 3400000,
                "type": "TV",
                "episodes": 64,
                "year": 2009,
                "genres": [{"name": "Action"}, {"name": "Adventure"}],
                "studios": [{"name": "Bones"}],
            }
        ]
    }
    assertions, quarantined, input_count = parse_jikan_top_json(payload, retrieved_at=TS)
    assert input_count == 1
    assert not quarantined
    assert assertions[0].normalized_score == 91.0
    assert assertions[0].studios == ["Bones"]


def test_parse_ann_ratings_and_news_html():
    ratings_html = """
    <table>
      <tr><th>#</th><th>Title</th><th>Rating</th><th>Votes</th></tr>
      <tr>
        <td>1</td>
        <td><a href="/encyclopedia/anime.php?id=10216">Fullmetal Alchemist: Brotherhood (TV)</a></td>
        <td>9.09</td>
        <td>14,250</td>
      </tr>
      <tr>
        <td>2</td>
        <td><a href="/encyclopedia/anime.php?id=27112">Frieren: Beyond Journey's End (TV)</a></td>
        <td>8.95</td>
        <td>3,412</td>
      </tr>
    </table>
    """
    assertions, quarantined, input_count = parse_ann_ratings_html(ratings_html, retrieved_at=TS)
    assert input_count == 2
    assert not quarantined
    assert assertions[0].raw_title == "Fullmetal Alchemist: Brotherhood"
    assert assertions[0].media_type == "TV"
    assert assertions[0].normalized_score == 90.9
    assert assertions[0].popularity_count == 14250
    assert assertions[0].source_record_id == "10216"

    news_html = """
    <div class="herald box news" data-topics="anime news">
      <div class="wrap">
        <h3><a href="/news/2026-12-26/new-anime-announced/.123456">New Anime Announced for Spring</a></h3>
        <time datetime="2026-12-26T10:00:00Z">Dec 26</time>
        <div class="category">Anime</div>
        <div class="preview"><span class="hook">Studio reveals teaser visual and cast.</span></div>
      </div>
    </div>
    """
    news = parse_ann_news_html(news_html)
    assert len(news) == 1
    assert news[0].title == "New Anime Announced for Spring"
    assert news[0].url.startswith("https://www.animenewsnetwork.com/news/")


def test_parse_kitsu_json():
    payload = {
        "data": [
            {
                "id": "3936",
                "attributes": {
                    "slug": "fullmetal-alchemist-brotherhood",
                    "canonicalTitle": "Fullmetal Alchemist: Brotherhood",
                    "titles": {"en": "Fullmetal Alchemist: Brotherhood", "en_jp": "Hagane no Renkinjutsushi"},
                    "abbreviatedTitles": ["FMAB"],
                    "averageRating": "88.45",
                    "ratingRank": 1,
                    "userCount": 420000,
                    "subtype": "TV",
                    "episodeCount": 64,
                    "startDate": "2009-04-05",
                    "status": "finished",
                },
                "relationships": {"categories": {"data": [{"type": "categories", "id": "10"}]}},
            }
        ],
        "included": [{"type": "categories", "id": "10", "attributes": {"title": "Action"}}],
    }
    assertions, quarantined, input_count = parse_kitsu_json(payload, retrieved_at=TS)
    assert input_count == 1
    assert not quarantined
    assert assertions[0].normalized_score == 88.45
    assert assertions[0].genres == ["Action"]
    assert "FMAB" in assertions[0].aliases


def test_parse_anilist_graphql_deduplicates():
    sample_media = {
        "id": 154587,
        "siteUrl": "https://anilist.co/anime/154587",
        "title": {"english": "Frieren: Beyond Journey’s End", "romaji": "Sousou no Frieren", "native": "葬送のフリーレン"},
        "synonyms": ["Frieren"],
        "averageScore": 91,
        "meanScore": 91,
        "popularity": 380000,
        "favourites": 42000,
        "format": "TV",
        "episodes": 28,
        "seasonYear": 2023,
        "status": "FINISHED",
        "genres": ["Adventure", "Drama", "Fantasy"],
        "studios": {"nodes": [{"name": "MADHOUSE"}]},
    }
    payload = {"data": {"top": {"media": [sample_media]}, "trending": {"media": [sample_media]}}}
    assertions, quarantined, input_count, skipped = parse_anilist_graphql(payload, retrieved_at=TS)
    assert input_count == 2
    assert skipped == 1
    assert len(assertions) == 1
    assert not quarantined
    assert assertions[0].studios == ["MADHOUSE"]


def test_inspect_anigraph_spa_and_kissanime_summary():
    spa_html = """
    <html>
      <head>
        <title>AniGraph — Anime Recommendations</title>
        <meta name="description" content="Graph-based anime discovery engine" />
        <script type="module" src="/assets/index-abc123.js"></script>
      </head>
      <body><div id="root"></div></body>
    </html>
    """
    assertions, quarantined, meta = inspect_anigraph_html(spa_html, retrieved_at=TS)
    assert not assertions
    assert not quarantined
    assert meta["page_title"] == "AniGraph — Anime Recommendations"
    assert "Vite / React SPA" in meta["tech_signals"]
    assert meta["script_bundles_count"] == 1

    ka_meta = parse_kissanime_summary(
        {
            "title": "KissAnime",
            "description": "Defunct anime streaming website",
            "extract": "KissAnime was a website focused on anime streaming that shut down in August 2020.",
            "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/KissAnime"}},
        }
    )
    assert ka_meta["shutdown_date"] == "2020-08-14"
    assert ka_meta["unofficial_clones_scraped"] is False


def test_antibot_challenge_detection():
    assert is_antibot_challenge(403, "Forbidden") is True
    assert is_antibot_challenge(429, "Too Many Requests") is True
    assert is_antibot_challenge(200, "<html><title>Just a moment...</title></html>") is True
    assert is_antibot_challenge(200, "<html><body>Top Anime List</body></html>") is False
