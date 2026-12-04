"""Build a static, extractive edition from collector output."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from common.models import Edition, EditionSection, RawFeedOutput, Story, StorySource
from processor.categorise import categorise
from processor.deduplicate import cluster_articles
from processor.review import write_cluster_review
from processor.summarise import summarise

ROOT = Path(__file__).resolve().parent.parent
REVIEWS_DIR = ROOT / "data" / "reviews"


def importance(cluster_size: int, source_count: int) -> int:
    return min(10, max(1, 4 + min(cluster_size, 3) + min(source_count, 2)))


def build_edition(raw: RawFeedOutput) -> Edition:
    clusters = cluster_articles(raw.articles)
    write_cluster_review(REVIEWS_DIR, raw.edition_date, raw.articles, clusters)
    stories: list[Story] = []
    for number, cluster in enumerate(clusters, start=1):
        lead = max(cluster, key=lambda article: article.published_at)
        sources = [
            StorySource(name=article.source, url=article.url, title=article.title, published_at=article.published_at)
            for article in sorted(cluster, key=lambda article: article.published_at, reverse=True)
        ]
        category = categorise(cluster)
        stories.append(
            Story(
                id=f"s-{raw.edition_date.replace('-', '')}-{number:03d}",
                title=lead.title,
                category=category,
                summary=lead.summary or lead.title,
                why_it_matters=None,
                published_at=lead.published_at,
                sources=sources,
                importance=importance(len(cluster), len({article.source for article in cluster})),
                summary_mode="extractive",
            )
        )
    stories.sort(key=lambda story: (-story.importance, story.published_at), reverse=False)
    sections = []
    for category in ("world", "india", "business", "technology", "science", "environment", "society"):
        section_stories = [story.id for story in stories if story.category == category]
        if section_stories:
            sections.append(EditionSection(key=category, stories=section_stories))
    summary_result = summarise(stories)
    stories = summary_result.stories
    return Edition(
        edition_date=raw.edition_date,
        generated_at=raw.generated_at,
        model=summary_result.model,
        sections=sections,
        stories=stories,
        stats={
            "articles_in": len(raw.articles),
            "stories_out": len(stories),
            "feeds_failed": raw.errors,
            "summary_mode": "ai" if any(story.summary_mode == "ai" for story in stories) else "extractive",
            "ai_calls": summary_result.calls,
        },
    )


def process(raw_path: Path, output_path: Path | None = None) -> Path:
    raw = RawFeedOutput.model_validate_json(raw_path.read_text(encoding="utf-8"))
    edition = build_edition(raw)
    output_path = output_path or ROOT / "data" / "editions" / f"{edition.edition_date}.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(edition.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
    update_index(output_path.parent, edition.edition_date)
    return output_path


def update_index(editions_dir: Path, edition_date: str) -> None:
    """Update the archive index without removing existing edition dates."""
    index_path = editions_dir / "index.json"
    if index_path.exists():
        index = json.loads(index_path.read_text(encoding="utf-8"))
        dates = set(index.get("dates", []))
    else:
        dates = set()
    dates.add(edition_date)
    index_path.write_text(
        json.dumps({"latest": max(dates), "dates": sorted(dates, reverse=True)}, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    raw_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "raw" / "2026-12-04.json"
    print(process(raw_path))
