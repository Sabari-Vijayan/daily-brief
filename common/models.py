"""Validated data contracts shared by pipeline stages."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RawArticle(BaseModel):
    """An article as collected from an RSS feed."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[0-9a-f]{12}$")
    title: str = Field(min_length=1)
    url: str = Field(min_length=1)
    source: str = Field(min_length=1)
    categories: list[str] = Field(min_length=1)
    summary: str = ""
    published_at: datetime
    fetched_at: datetime

    @field_validator("published_at", "fetched_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("datetime must be timezone-aware")
        return value


class RawFeedOutput(BaseModel):
    """The collector's complete output file."""

    model_config = ConfigDict(extra="forbid")

    edition_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    generated_at: datetime
    articles: list[RawArticle]
    errors: list[str] = []

    @field_validator("generated_at")
    @classmethod
    def require_generated_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("generated_at must be timezone-aware")
        return value


class StorySource(BaseModel):
    """One original source attached to a clustered story."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    url: str = Field(min_length=1)
    title: str = Field(min_length=1)
    published_at: datetime


class Story(BaseModel):
    """A group of articles describing one real-world event."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^s-\d{8}-\d{3}$")
    title: str = Field(min_length=1)
    category: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    why_it_matters: str | None = None
    published_at: datetime
    sources: list[StorySource] = Field(min_length=1)
    importance: int = Field(ge=1, le=10)
    summary_mode: str = Field(pattern=r"^(ai|extractive)$")


class EditionSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1)
    stories: list[str]


class Edition(BaseModel):
    """The processor's complete edition output."""

    model_config = ConfigDict(extra="forbid")

    edition_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    generated_at: datetime
    model: str | None = None
    sections: list[EditionSection]
    stories: list[Story]
    stats: dict[str, object]
