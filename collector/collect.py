"""Fetch and normalize RSS articles into a validated raw JSON file."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import UTC, datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

import feedparser
from dateutil import parser as date_parser

from common.models import RawArticle, RawFeedOutput

ROOT = Path(__file__).resolve().parent.parent
FEEDS_PATH = ROOT / "collector" / "feeds.json"
RAW_DIR = ROOT / "data" / "raw"
USER_AGENT = "DailyBrief/0.1 (+https://github.com/; RSS reader)"
FETCH_TIMEOUT_SECONDS = 20
LOOKBACK = timedelta(hours=36)
IST = timezone(timedelta(hours=5, minutes=30), name="IST")
TRACKING_PARAMETERS = {
    "ocid",
    "output",
    "ref",
    "referrer",
    "s_campaign",
    "at_campaign",
    "at_medium",
    "utm_campaign",
    "utm_medium",
    "utm_source",
    "utm_term",
}


def normalise_url(url: str) -> str:
    """Return a stable URL suitable for identity and deduplication."""
    parts = urlsplit(url.strip())
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() not in TRACKING_PARAMETERS and not key.lower().startswith("utm_") and not key.lower().startswith("at_")
    ]
    host = parts.hostname.lower() if parts.hostname else ""
    netloc = host
    if parts.port and not ((parts.scheme.lower() == "http" and parts.port == 80) or (parts.scheme.lower() == "https" and parts.port == 443)):
        netloc = f"{host}:{parts.port}"
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), netloc, path, urlencode(query), ""))


def article_id(url: str) -> str:
    return hashlib.sha1(normalise_url(url).encode("utf-8")).hexdigest()[:12]


def clean_text(value: str | None) -> str:
    """Strip tags and decode entities from RSS text."""
    if not value:
        return ""
    without_tags = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", unescape(without_tags)).strip()


def parse_published_date(entry: Any) -> datetime | None:
    """Parse an RSS entry date and normalize it to UTC."""
    for field in ("published", "updated", "created"):
        value = entry.get(field)
        if value:
            try:
                parsed = date_parser.parse(value)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=UTC)
                return parsed.astimezone(UTC)
            except (TypeError, ValueError, OverflowError):
                continue
    return None


def fetch_feed(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml, text/xml"})
    with urlopen(request, timeout=FETCH_TIMEOUT_SECONDS) as response:
        return response.read()


def load_feeds(path: Path = FEEDS_PATH) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as file:
        feeds = json.load(file)
    if not isinstance(feeds, list):
        raise ValueError("feeds.json must contain a list")
    return feeds


def collect_articles(
    feeds: list[dict[str, str]],
    now: datetime,
    fetcher=fetch_feed,
) -> tuple[list[RawArticle], list[str]]:
    """Collect all feeds, retaining errors instead of aborting the run."""
    cutoff = now.astimezone(UTC) - LOOKBACK
    articles: dict[str, RawArticle] = {}
    errors: list[str] = []

    for feed in feeds:
        name = feed["name"]
        try:
            parsed = feedparser.parse(fetcher(feed["url"]))
            if getattr(parsed, "bozo", False) and not parsed.entries:
                raise ValueError("invalid feed with no entries")
            fetched_at = now.astimezone(UTC)
            for entry in parsed.entries:
                url = normalise_url(entry.get("link", ""))
                published_at = parse_published_date(entry)
                title = clean_text(entry.get("title"))
                if not url or not title or published_at is None or published_at < cutoff:
                    continue
                categories = {feed["category"]}
                existing = articles.get(article_id(url))
                if existing:
                    categories.update(existing.categories)
                    articles[existing.id] = existing.model_copy(update={"categories": sorted(categories)})
                    continue
                article = RawArticle(
                    id=article_id(url),
                    title=title,
                    url=url,
                    source=name,
                    categories=sorted(categories),
                    summary=clean_text(entry.get("summary") or entry.get("description")),
                    published_at=published_at,
                    fetched_at=fetched_at,
                )
                articles[article.id] = article
        except Exception as exc:  # one broken feed must not stop the edition
            errors.append(f"{name}: {exc}")

    return sorted(articles.values(), key=lambda item: item.published_at, reverse=True), errors


def edition_date(now: datetime) -> str:
    return now.astimezone(IST).date().isoformat()


def collect(output_dir: Path = RAW_DIR, now: datetime | None = None) -> Path:
    now = now or datetime.now(UTC)
    articles, errors = collect_articles(load_feeds(), now)
    output = RawFeedOutput(
        edition_date=edition_date(now),
        generated_at=now.astimezone(UTC),
        articles=articles,
        errors=errors,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{output.edition_date}.json"
    path.write_text(json.dumps(output.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    try:
        print(collect())
    except Exception as exc:
        print(f"collector failed: {exc}", file=sys.stderr)
        raise
