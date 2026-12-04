from datetime import UTC, datetime

from common.models import RawArticle
from processor.review import render_cluster_review


def test_cluster_review_is_compact_and_contains_members():
    first = RawArticle(
        id="1" * 12,
        title="A major event happens",
        url="https://example.com/1",
        source="One",
        categories=["world"],
        summary="A short source summary.",
        published_at=datetime(2026, 12, 4, tzinfo=UTC),
        fetched_at=datetime(2026, 12, 4, tzinfo=UTC),
    )
    second = first.model_copy(
        update={
            "id": "2" * 12,
            "url": "https://example.com/2",
            "source": "Two",
            "title": "Major event happens today",
        }
    )
    report = render_cluster_review("2026-12-04", [first, second], [[first, second]])
    assert "Cluster review" in report
    assert "One" in report and "Two" in report
    assert "similarity" in report
