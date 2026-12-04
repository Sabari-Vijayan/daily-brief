from datetime import UTC, datetime
from pathlib import Path

import feedparser

from collector.collect import (
    article_id,
    clean_text,
    collect_articles,
    edition_date,
    normalise_url,
    parse_published_date,
)


FIXTURE = Path(__file__).parent / "fixtures" / "sample.xml"


def test_normalise_url_removes_tracking_and_fragment():
    assert normalise_url("HTTPS://Example.com/story/?utm_source=rss&at_medium=RSS&x=1#comments") == "https://example.com/story?x=1"


def test_article_id_is_stable():
    assert article_id("https://example.com/story/") == article_id("https://example.com/story#top")


def test_clean_text_strips_html():
    assert clean_text("<p>Hello&nbsp;world</p> <b>today</b>") == "Hello world today"


def test_parse_date_is_utc():
    entry = {"published": "Fri, 04 Dec 2026 08:30:00 +0530"}
    assert parse_published_date(entry) == datetime(2026, 12, 4, 3, 0, tzinfo=UTC)


def test_edition_date_uses_ist():
    assert edition_date(datetime(2026, 12, 3, 23, 0, tzinfo=UTC)) == "2026-12-04"


def test_duplicate_url_merges_categories_and_broken_feed_is_recorded():
    xml = FIXTURE.read_bytes()

    def fetcher(url):
        if url == "broken":
            raise OSError("connection refused")
        return xml

    feeds = [
        {"name": "World", "url": "feed-1", "category": "world"},
        {"name": "Technology", "url": "feed-2", "category": "technology"},
        {"name": "Broken", "url": "broken", "category": "science"},
    ]
    articles, errors = collect_articles(feeds, datetime(2026, 12, 4, 12, tzinfo=UTC), fetcher)
    assert len(articles) == 1
    assert articles[0].categories == ["technology", "world"]
    assert len(errors) == 1
