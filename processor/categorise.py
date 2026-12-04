"""Assign a final section to a story using transparent keyword rules."""

import re

from common.models import RawArticle

SECTION_KEYWORDS = {
    "technology": {"technology", "tech", "software", "ai", "artificial", "cyber", "chip", "internet"},
    "science": {"science", "nasa", "space", "research", "health", "virus", "climate", "weather"},
    "business": {"business", "bank", "market", "economy", "economic", "company", "trade", "stock"},
    "environment": {"environment", "emissions", "carbon", "climate", "wildfire", "drought"},
    "india": {"india", "indian", "delhi", "mumbai", "modi"},
    "society": {"society", "education", "school", "crime", "court", "election", "police"},
}


def categorise(cluster: list[RawArticle]) -> str:
    """Choose one section, using feed categories only as a secondary signal."""
    text = " ".join(f"{article.title} {article.summary}".lower() for article in cluster)
    words = set(re.findall(r"[a-z0-9]+", text))
    scores = {section: sum(keyword in words for keyword in keywords) for section, keywords in SECTION_KEYWORDS.items()}
    best_section, best_score = max(scores.items(), key=lambda item: item[1])
    if best_score:
        return best_section
    category_counts: dict[str, int] = {}
    for article in cluster:
        for category in article.categories:
            category_counts[category] = category_counts.get(category, 0) + 1
    return max(category_counts, key=category_counts.get) if category_counts else "world"
