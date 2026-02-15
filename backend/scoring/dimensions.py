"""Individual scoring dimension functions for news article relevance.

Each function returns a float 0.0-1.0 representing the article's score
on that dimension. These are rule-based (free, deterministic) except for
ai_pm_relevance which leverages the AI-assigned impact_level from summarization.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone

# ── AI PM Relevance (25%) ──────────────────────────────────────────────
# Leverages Claude's AI-assigned impact_level + topic categories
# No additional API cost — already computed during summarization

# High-value categories for AI Product Managers
_PM_PRIORITY_CATEGORIES = {
    "Product Launch": 0.95,
    "Model Release": 0.90,
    "Developer Tools": 0.90,
    "Research Breakthrough": 0.80,
    "Industry Trend": 0.75,
    "Funding/M&A": 0.70,
    "Infrastructure": 0.70,
    "AI in Healthcare": 0.65,
    "AI in EdTech": 0.65,
    "Policy/Regulation": 0.60,
    "Responsible AI": 0.60,
    "Hiring/Org Changes": 0.50,
}

_IMPACT_SCORES = {
    "Breaking": 1.0,
    "High": 0.85,
    "Medium": 0.55,
    "Low": 0.30,
}

# Keywords that boost PM relevance
_PM_KEYWORDS = [
    "api", "sdk", "launch", "release", "product", "pricing", "enterprise",
    "developer", "integration", "platform", "feature", "update", "roadmap",
    "benchmark", "performance", "latency", "cost", "token", "fine-tun",
    "deploy", "production", "scale", "migration", "deprecat", "breaking change",
    "agent", "tool use", "function call", "multimodal", "context window",
    "open source", "oss", "license", "rag", "retrieval", "embedding",
]


def score_ai_pm_relevance(
    impact_level: str | None,
    categories: list[str] | None,
    title: str,
    summary: str | None,
) -> float:
    """Score how relevant this article is to AI Product Managers.

    Combines:
    - AI-assigned impact level (40% weight)
    - Category relevance (35% weight)
    - PM keyword density in title+summary (25% weight)
    """
    # Impact component
    impact_score = _IMPACT_SCORES.get(impact_level or "Medium", 0.55)

    # Category component — take the max category score
    cat_score = 0.3  # default for uncategorized
    if categories:
        cat_scores = [
            _PM_PRIORITY_CATEGORIES.get(cat, 0.4) for cat in categories
        ]
        cat_score = max(cat_scores) if cat_scores else 0.3

    # Keyword component
    text = f"{title} {summary or ''}".lower()
    keyword_hits = sum(1 for kw in _PM_KEYWORDS if kw in text)
    keyword_score = min(keyword_hits / 5.0, 1.0)  # 5+ keywords = 1.0

    return impact_score * 0.40 + cat_score * 0.35 + keyword_score * 0.25


# ── Recency (20%) ──────────────────────────────────────────────────────
# Exponential decay: 1.0 at 0h, 0.5 at 12h, ~0.1 at 48h


def score_recency(published_at: str | None, scraped_at: str | None) -> float:
    """Score based on how recent the article is. Exponential decay."""
    ts = published_at or scraped_at
    if not ts:
        return 0.3  # Unknown date gets middling score

    try:
        # Parse ISO format
        if ts.endswith("Z"):
            ts = ts.replace("Z", "+00:00")
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return 0.3

    now = datetime.now(timezone.utc)
    hours_old = max(0, (now - dt).total_seconds() / 3600)

    # Exponential decay: half-life of 12 hours
    # score = e^(-0.0578 * hours)  where 0.0578 = ln(2)/12
    decay_rate = math.log(2) / 12.0
    return max(0.05, math.exp(-decay_rate * hours_old))


# ── Source Authority (15%) ──────────────────────────────────────────────
# Based on the tier system defined in sources.json

_TIER_SCORES = {
    1: 1.0,   # TechCrunch, Verge, OpenAI, Anthropic, etc.
    2: 0.70,  # Meta AI, Import AI, The Batch, etc.
    3: 0.45,  # Healthcare IT News, EdSurge, MedTech Dive
}


def score_source_authority(tier: int | None) -> float:
    """Score based on the source's tier level."""
    return _TIER_SCORES.get(tier or 2, 0.5)


# ── Cross-Source Coverage (15%) ─────────────────────────────────────────
# How many distinct sources are covering the same story?
# Uses title similarity (word overlap) to detect convergence.


def _normalize_title(title: str) -> set[str]:
    """Extract significant words from a title for comparison."""
    stop_words = {
        "the", "a", "an", "in", "on", "at", "to", "for", "of", "is", "are",
        "was", "were", "and", "or", "but", "not", "with", "by", "from",
        "its", "it", "this", "that", "how", "what", "why", "when", "who",
        "new", "says", "report", "could", "will", "may", "has", "have",
    }
    words = set(re.findall(r"[a-z0-9]+", title.lower()))
    return words - stop_words


def score_cross_source_coverage(
    title: str,
    all_recent_articles: list[dict],
    own_source_id: int | None,
) -> float:
    """Score based on how many different sources cover a similar story.

    Args:
        title: The article's title
        all_recent_articles: List of dicts with 'title', 'source_id' from last 24h
        own_source_id: The article's source_id (excluded from count)

    Returns: 0.0-1.0 score
    """
    if not all_recent_articles:
        return 0.2

    own_words = _normalize_title(title)
    if len(own_words) < 2:
        return 0.2

    covering_sources: set[int] = set()

    for other in all_recent_articles:
        other_source = other.get("source_id")
        if other_source == own_source_id:
            continue

        other_words = _normalize_title(other.get("title", ""))
        if len(other_words) < 2:
            continue

        overlap = len(own_words & other_words)
        union = len(own_words | other_words)
        jaccard = overlap / union if union > 0 else 0

        if jaccard >= 0.35:  # ~35% word overlap = likely same story
            covering_sources.add(other_source)

    n_sources = len(covering_sources)
    # 0 sources = 0.2, 1 = 0.4, 2 = 0.6, 3 = 0.8, 4+ = 1.0
    return min(0.2 + n_sources * 0.2, 1.0)


# ── Domain Relevance (15%) ──────────────────────────────────────────────
# How relevant is this to the AI/ML domain specifically?

_AI_DOMAIN_KEYWORDS = [
    "artificial intelligence", "machine learning", "deep learning",
    "neural network", "large language model", "llm", "gpt", "claude",
    "gemini", "transformer", "diffusion", "generative ai", "gen ai",
    "computer vision", "nlp", "natural language", "reinforcement learning",
    "ai model", "ai agent", "ai safety", "alignment", "hallucination",
    "chatbot", "copilot", "openai", "anthropic", "google deepmind",
    "meta ai", "mistral", "hugging face", "pytorch", "tensorflow",
    "fine-tuning", "prompt engineering", "embedding", "vector",
    "rag", "retrieval augmented", "multimodal", "text-to-image",
    "text-to-video", "speech-to-text", "ai chip", "gpu", "tpu",
    "inference", "training", "benchmark", "evaluation",
]


def score_domain_relevance(title: str, content: str | None) -> float:
    """Score how relevant the article is to AI/ML domain."""
    text = f"{title} {content or ''}".lower()

    if len(text) < 20:
        return 0.3

    # Count keyword matches (use first 2000 chars of content to be fast)
    text_sample = text[:2000]
    hits = sum(1 for kw in _AI_DOMAIN_KEYWORDS if kw in text_sample)

    # 0 hits = 0.1, 1 = 0.3, 2 = 0.5, 3 = 0.7, 5+ = 1.0
    if hits == 0:
        return 0.1
    elif hits <= 2:
        return 0.2 + hits * 0.15
    else:
        return min(0.5 + (hits - 2) * 0.1, 1.0)


# ── Novelty (10%) ──────────────────────────────────────────────────────
# Is this genuinely new info, or a rehash of existing coverage?
# Primary source announcements (OpenAI, Anthropic, Google blogs) get a boost.

_PRIMARY_SOURCE_SLUGS = {
    "openai-news", "anthropic-news", "google-ai-blog", "meta-ai-blog",
}

# Novelty keywords that suggest original reporting / announcements
_NOVELTY_KEYWORDS = [
    "announce", "unveil", "introduce", "launch", "release",
    "first look", "exclusive", "breaking", "just released",
    "now available", "open source", "published", "paper",
]


def score_novelty(
    title: str,
    source_slug: str | None,
    summary: str | None,
) -> float:
    """Score how novel/original this article is.

    Primary source announcements get a boost. Articles with novelty
    keywords in their titles also score higher.
    """
    score = 0.4  # Base novelty score

    # Primary source bonus (+0.3)
    if source_slug in _PRIMARY_SOURCE_SLUGS:
        score += 0.3

    # Novelty keyword bonus (up to +0.3)
    text = f"{title} {summary or ''}".lower()
    hits = sum(1 for kw in _NOVELTY_KEYWORDS if kw in text)
    score += min(hits * 0.1, 0.3)

    return min(score, 1.0)
