"""Registry of all AniGraph Scrapling source adapters."""

from scraper.sources.anilist import AniListScraper
from scraper.sources.anigraph import AniGraphScraper
from scraper.sources.animenewsnetwork import AnimeNewsNetworkScraper
from scraper.sources.base import BaseSourceScraper, ScrapeResult
from scraper.sources.kissanime import KissAnimeArchiveScraper
from scraper.sources.kitsu import KitsuScraper
from scraper.sources.myanimelist import MyAnimeListScraper

ALL_SOURCES: list[type[BaseSourceScraper]] = [
    MyAnimeListScraper,
    AnimeNewsNetworkScraper,
    KitsuScraper,
    AniListScraper,
    AniGraphScraper,
    KissAnimeArchiveScraper,
]

__all__ = [
    "ALL_SOURCES",
    "BaseSourceScraper",
    "ScrapeResult",
    "MyAnimeListScraper",
    "AnimeNewsNetworkScraper",
    "KitsuScraper",
    "AniListScraper",
    "AniGraphScraper",
    "KissAnimeArchiveScraper",
]
