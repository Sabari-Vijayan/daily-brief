"""Generate a compact human-review artifact for clustering decisions."""

from __future__ import annotations

from pathlib import Path

from common.models import RawArticle
from processor.categorise import categorise
from processor.deduplicate import similarity_score


def excerpt(text: str, limit: int = 180) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def render_cluster_review(edition_date: str, articles: list[RawArticle], clusters: list[list[RawArticle]]) -> str:
    lines = [
        f"# Cluster review — {edition_date}",
        "",
        "Review this file for wrong merges, missed merges, and incorrect categories. "
        "Scores are TF-IDF cosine similarity heuristics, not editorial truth.",
        "",
        f"**Articles:** {len(articles)}  **Clusters:** {len(clusters)}",
        "",
    ]
    for number, cluster in enumerate(clusters, start=1):
        representative = cluster[0]
        if len(cluster) == 1:
            score = "singleton"
        else:
            scores = [similarity_score(representative, article, articles) for article in cluster[1:]]
            score = f"min similarity: {min(scores):.2f}; mean: {sum(scores) / len(scores):.2f}"
        lines.extend([
            f"## Cluster {number:03d} · {len(cluster)} article(s) · `{categorise(cluster)}` · {score}",
            "",
        ])
        for article in cluster:
            lines.append(f"- **{article.source}:** {article.title}")
            if article.summary:
                lines.append(f"  - {excerpt(article.summary)}")
        lines.append("")
    return "\n".join(lines)


def write_cluster_review(
    output_dir: Path,
    edition_date: str,
    articles: list[RawArticle],
    clusters: list[list[RawArticle]],
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{edition_date}-clusters.md"
    path.write_text(render_cluster_review(edition_date, articles, clusters), encoding="utf-8")
    return path
