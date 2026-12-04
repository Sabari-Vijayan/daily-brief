from datetime import UTC, datetime

from common.models import RawArticle, RawFeedOutput
from processor.categorise import categorise
from processor.deduplicate import cluster_articles
from processor.process import build_edition


def article(number: str, title: str, summary: str, category: str = "world") -> RawArticle:
    return RawArticle(
        id=number * 12,
        title=title,
        url=f"https://example.com/{number}",
        source=f"Source {number}",
        categories=[category],
        summary=summary,
        published_at=datetime(2026, 12, 4, 1, int(number), tzinfo=UTC),
        fetched_at=datetime(2026, 12, 4, 2, tzinfo=UTC),
    )


def test_cluster_merges_same_event_but_not_unrelated_articles():
    articles = [
        article("1", "Mars mission launches successfully", "The space agency launched a Mars mission today."),
        article("2", "Space agency launches Mars mission", "A Mars mission launch was successful today."),
        article("3", "Central bank raises interest rates", "The bank raised rates to fight inflation.", "business"),
    ]
    clusters = cluster_articles(articles)
    assert sorted(map(len, clusters)) == [1, 2]


def test_categorise_prefers_content_over_feed_hint():
    articles = [article("1", "New chip technology unveiled", "A technology company announced a new processor.", "world")]
    assert categorise(articles) == "technology"


def test_build_edition_uses_extractive_fallback_and_stats():
    raw = RawFeedOutput(
        edition_date="2026-12-04",
        generated_at=datetime(2026, 12, 4, 2, tzinfo=UTC),
        articles=[article("1", "New chip technology unveiled", "A new processor was announced.")],
        errors=["Broken: timeout"],
    )
    edition = build_edition(raw)
    assert edition.stories[0].summary_mode == "extractive"
    assert edition.stats["articles_in"] == 1
    assert edition.stats["feeds_failed"] == ["Broken: timeout"]
    assert edition.stats["ai_calls"] == 0
