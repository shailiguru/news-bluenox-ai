from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


# --- Articles ---

class ArticleScoreBreakdown(BaseModel):
    ai_pm_relevance: Optional[float] = None
    recency: Optional[float] = None
    source_authority: Optional[float] = None
    cross_source_coverage: Optional[float] = None
    domain_relevance: Optional[float] = None
    novelty: Optional[float] = None


class ArticleResponse(BaseModel):
    id: int
    external_id: Optional[str] = None
    source_id: Optional[int] = None
    source_name: Optional[str] = None
    source_tier: Optional[int] = None
    title: str
    url: str
    author: Optional[str] = None
    published_at: Optional[str] = None
    scraped_at: Optional[str] = None
    ai_headline: Optional[str] = None
    summary: Optional[str] = None
    ai_key_takeaway: Optional[str] = None
    impact_level: Optional[str] = None
    topics: Optional[list[str]] = None
    is_breaking: bool = False
    relevance_score: Optional[float] = None
    score_breakdown: Optional[ArticleScoreBreakdown] = None


# --- Sources ---

class SourceResponse(BaseModel):
    id: int
    name: str
    slug: str
    url: str
    rss_url: Optional[str] = None
    tier: int
    scrape_method: str
    is_active: bool
    article_count: int = 0


# --- Scrape ---

class ScrapeResult(BaseModel):
    status: str
    new_articles: int = 0
    summarized: int = 0
    errors: list[str] = []
    duration_seconds: float = 0.0


class ScrapeStatus(BaseModel):
    status: str  # 'running', 'completed', 'failed'
    result: Optional[ScrapeResult] = None


# --- Settings ---

class SettingsResponse(BaseModel):
    settings: dict[str, str]


class SettingsUpdate(BaseModel):
    settings: dict[str, str]
