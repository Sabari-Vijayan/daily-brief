"""Optional Gemini editorial stage with strict validation and fallback."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from urllib.parse import quote
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field, ValidationError

from common.models import Story

GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
MAX_STORIES_PER_BATCH = 20
TIMEOUT_SECONDS = 45


class AIStoryFields(BaseModel):
    summary: str = Field(min_length=1)
    why_it_matters: str | None = None
    importance: int = Field(ge=1, le=10)


class AIBatch(BaseModel):
    stories: dict[str, AIStoryFields]


@dataclass
class SummaryResult:
    stories: list[Story]
    calls: int
    model: str | None


def prompt_for(stories: list[Story]) -> str:
    payload = [
        {
            "id": story.id,
            "title": story.title,
            "source_text": story.summary,
            "source_count": len(story.sources),
        }
        for story in stories
    ]
    return (
        "You are an exacting news editor. Use ONLY the supplied title and source_text. "
        "Do not invent facts, names, numbers, dates, causes, or context. "
        "Write a neutral 2-3 sentence summary. why_it_matters is short, hedged analysis; "
        "use null when analysis is not supported. Importance is 1-10 based on impact, "
        "novelty, consequence, and reporting reliability; source_count is only a signal. "
        "Return JSON exactly as {\"stories\": {\"story-id\": {\"summary\": string, "
        "\"why_it_matters\": string|null, \"importance\": integer}}}.\n\n"
        + json.dumps(payload, ensure_ascii=False)
    )


def call_gemini(prompt: str, model: str, api_key: str) -> AIBatch:
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    url = GEMINI_ENDPOINT.format(model=quote(model, safe=""), key=quote(api_key, safe=""))
    request = Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "DailyBrief/0.1"},
        method="POST",
    )
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        response_data = json.loads(response.read())
    text = response_data["candidates"][0]["content"]["parts"][0]["text"]
    if text.startswith("```"):
        text = text.strip().removeprefix("```json").removesuffix("```").strip()
    return AIBatch.model_validate_json(text)


def summarise(stories: list[Story], api_key: str | None = None, model: str | None = None) -> SummaryResult:
    """Enhance stories with Gemini, falling back per batch to extractive text."""
    api_key = api_key or os.getenv("GEMINI_API_KEY")
    model = model or os.getenv("GEMINI_MODEL")
    if not api_key or not model or not stories:
        return SummaryResult(stories=stories, calls=0, model=None)

    enhanced = list(stories)
    calls = 0
    for start in range(0, len(stories), MAX_STORIES_PER_BATCH):
        batch = stories[start : start + MAX_STORIES_PER_BATCH]
        result: AIBatch | None = None
        for attempt in range(2):
            try:
                result = call_gemini(prompt_for(batch), model, api_key)
                calls += 1
                break
            except (OSError, KeyError, IndexError, json.JSONDecodeError, ValidationError, ValueError):
                if attempt == 0:
                    time.sleep(1)
        if result is None:
            continue
        by_id = result.stories
        for index, story in enumerate(enhanced[start : start + len(batch)], start=start):
            fields = by_id.get(story.id)
            if fields:
                enhanced[index] = story.model_copy(
                    update={
                        "summary": fields.summary,
                        "why_it_matters": fields.why_it_matters,
                        "importance": fields.importance,
                        "summary_mode": "ai",
                    }
                )
    return SummaryResult(stories=enhanced, calls=calls, model=model if calls else None)
