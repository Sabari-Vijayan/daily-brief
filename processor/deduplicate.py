"""Conservative clustering for articles covering the same event."""

from __future__ import annotations

import math
import re
from collections import Counter

from common.models import RawArticle

TOKEN_RE = re.compile(r"[a-z0-9]+")
DEFAULT_SIMILARITY_THRESHOLD = 0.50
STOPWORDS = {"a", "an", "and", "as", "at", "for", "in", "of", "on", "the", "to", "with"}


def tokens(text: str) -> set[str]:
    return {token for token in TOKEN_RE.findall(text.lower()) if token not in STOPWORDS and len(token) > 2}


def text_for(article: RawArticle) -> str:
    return f"{article.title} {article.summary}"


def cosine_similarity(left: Counter[str], right: Counter[str], idf: dict[str, float]) -> float:
    common = set(left) | set(right)
    left_norm = math.sqrt(sum((left[token] * idf.get(token, 1.0)) ** 2 for token in common))
    right_norm = math.sqrt(sum((right[token] * idf.get(token, 1.0)) ** 2 for token in common))
    if not left_norm or not right_norm:
        return 0.0
    dot = sum((left[token] * idf.get(token, 1.0)) * (right[token] * idf.get(token, 1.0)) for token in common)
    return dot / (left_norm * right_norm)


def similarity_score(left: RawArticle, right: RawArticle, corpus: list[RawArticle]) -> float:
    """Return the TF-IDF cosine score used by the clustering heuristic."""
    documents = [tokens(text_for(article)) for article in corpus]
    document_frequency = Counter(token for document in documents for token in document)
    total = len(documents)
    idf = {token: math.log((1 + total) / (1 + frequency)) + 1 for token, frequency in document_frequency.items()}
    return cosine_similarity(Counter(tokens(text_for(left))), Counter(tokens(text_for(right))), idf)


def cluster_articles(
    articles: list[RawArticle],
    threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
) -> list[list[RawArticle]]:
    """Cluster conservatively using TF-IDF similarity and title overlap.

    A new article joins a cluster only when it is similar to the cluster's
    representative. This intentionally favors missed merges over wrong merges.
    """
    if not articles:
        return []
    documents = [tokens(text_for(article)) for article in articles]
    document_frequency = Counter(token for document in documents for token in document)
    total = len(documents)
    idf = {token: math.log((1 + total) / (1 + frequency)) + 1 for token, frequency in document_frequency.items()}
    vectors = [Counter(document) for document in documents]
    clusters: list[list[int]] = []

    for index, article in enumerate(articles):
        best_cluster: list[int] | None = None
        best_score = 0.0
        article_title_tokens = tokens(article.title)
        for cluster in clusters:
            representative = cluster[0]
            title_tokens = tokens(articles[representative].title)
            overlap = len(article_title_tokens & title_tokens) / max(1, min(len(article_title_tokens), len(title_tokens)))
            score = cosine_similarity(vectors[index], vectors[representative], idf)
            if score >= threshold and overlap >= 0.25 and score > best_score:
                best_cluster, best_score = cluster, score
        if best_cluster is None:
            clusters.append([index])
        else:
            best_cluster.append(index)
    return [[articles[index] for index in cluster] for cluster in clusters]
