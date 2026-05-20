"""Canonical schemas for raw and normalized news items.

Every crawler MUST produce a `RawArticle`. The normalizer turns it into a
`NormalizedNews` ready for storage and downstream NER / graph ingestion.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, HttpUrl, model_validator


class Market(str, Enum):
    TW = "TW"
    US = "US"
    GLOBAL = "GLOBAL"
    UNKNOWN = "UNKNOWN"


class Language(str, Enum):
    ZH_TW = "zh-TW"
    ZH_CN = "zh-CN"
    EN = "en"
    JA = "ja"
    UNKNOWN = "unknown"


class RawArticle(BaseModel):
    """Output of a crawler. Faithful to the source, minimal interpretation."""

    source: str = Field(description="Source slug, e.g. 'ctee'")
    url: HttpUrl
    fetched_at: datetime
    http_status: int
    html: str = Field(description="Raw HTML, may be large")
    headers: dict[str, str] = Field(default_factory=dict)

    # Optional pre-parsed hints if the crawler can cheaply extract them
    title_hint: Optional[str] = None
    published_at_hint: Optional[datetime] = None
    category_hint: Optional[str] = None


class NormalizedNews(BaseModel):
    """Schema written to storage. Stable contract for downstream consumers."""

    id: str = Field(description="Stable hash of canonical URL")
    source: str
    url: HttpUrl
    canonical_url: HttpUrl

    published_at: datetime
    fetched_at: datetime

    title: str
    summary: Optional[str] = None
    body: str
    body_text_length: int = 0

    author: Optional[str] = None
    category: Optional[str] = None
    tags: list[str] = Field(default_factory=list)

    language: Language = Language.ZH_TW
    market: Market = Market.UNKNOWN

    # Entities — filled by enrichment, optional at ingest time
    tickers: list[str] = Field(default_factory=list, description="Resolved against master list")
    companies_mentioned: list[str] = Field(default_factory=list)
    persons_mentioned: list[str] = Field(default_factory=list)

    # Deduplication
    simhash: Optional[str] = None

    @model_validator(mode="after")
    def _compute_length(self) -> "NormalizedNews":
        if not self.body_text_length:
            object.__setattr__(self, "body_text_length", len(self.body or ""))
        return self
