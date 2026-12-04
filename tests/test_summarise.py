from datetime import UTC, datetime

from common.models import Story, StorySource
from processor.summarise import summarise


def test_summarise_without_credentials_keeps_extractive_story():
    source = StorySource(
        name="Example",
        url="https://example.com/news",
        title="An event",
        published_at=datetime(2026, 12, 4, tzinfo=UTC),
    )
    story = Story(
        id="s-20261204-001",
        title="An event",
        category="world",
        summary="The supplied source says an event happened.",
        published_at=source.published_at,
        sources=[source],
        importance=5,
        summary_mode="extractive",
    )
    result = summarise([story], api_key=None, model=None)
    assert result.calls == 0
    assert result.stories[0].summary_mode == "extractive"
