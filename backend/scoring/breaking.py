"""Breaking news detection logic.

Detects breaking news using multiple signals:
1. Multi-source convergence — 3+ Tier 1 sources covering same story within 3h
2. Primary source announcements — Posts from OpenAI/Anthropic/Google blogs
   with AI-assigned "Breaking" impact level
3. AI-assigned impact — Claude flagged as "Breaking" during summarization
4. High cross-source + high relevance score combo

A story is marked as breaking if ANY of these conditions are met.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

from backend.database import get_db

logger = logging.getLogger(__name__)

# Sources whose blog posts are primary announcements
_PRIMARY_ANNOUNCEMENT_SLUGS = {
    "openai-news", "anthropic-news", "google-ai-blog", "meta-ai-blog",
}

# Minimum number of Tier 1 sources for multi-source convergence
_CONVERGENCE_THRESHOLD = 3
_CONVERGENCE_WINDOW_HOURS = 3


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


def _check_convergence(
    title: str,
    source_id: int | None,
    recent_tier1: list[dict],
) -> bool:
    """Check if 3+ Tier 1 sources cover the same story."""
    if len(recent_tier1) < _CONVERGENCE_THRESHOLD:
        return False

    own_words = _normalize_title(title)
    if len(own_words) < 3:
        return False

    covering_sources: set[int] = set()
    if source_id is not None:
        covering_sources.add(source_id)

    for other in recent_tier1:
        other_source = other.get("source_id")
        if other_source is None:
            continue

        other_words = _normalize_title(other.get("title", ""))
        if len(other_words) < 3:
            continue

        overlap = len(own_words & other_words)
        union = len(own_words | other_words)
        jaccard = overlap / union if union > 0 else 0

        if jaccard >= 0.30:  # 30% overlap threshold
            covering_sources.add(other_source)

    return len(covering_sources) >= _CONVERGENCE_THRESHOLD


def detect_breaking(
    article: dict,
    recent_tier1: list[dict] | None = None,
) -> bool:
    """Determine if an article qualifies as breaking news.

    Args:
        article: Dict with: title, impact_level, source_slug, source_id,
                 source_tier, relevance_score
        recent_tier1: Recent Tier 1 articles for convergence check.
                     Each needs: title, source_id

    Returns: True if the article should be flagged as breaking.
    """
    # Signal 1: AI-assigned "Breaking" impact during summarization
    if article.get("impact_level") == "Breaking":
        logger.info(f"Breaking (AI-assigned): {article.get('title', '')[:60]}")
        return True

    # Signal 2: Primary source announcement with "High" impact
    source_slug = article.get("source_slug") or article.get("slug", "")
    if source_slug in _PRIMARY_ANNOUNCEMENT_SLUGS:
        if article.get("impact_level") in ("High", "Breaking"):
            logger.info(
                f"Breaking (primary source + High impact): "
                f"{article.get('title', '')[:60]}"
            )
            return True

    # Signal 3: Multi-source convergence (3+ Tier 1 sources within 3h)
    if recent_tier1 and _check_convergence(
        title=article.get("title", ""),
        source_id=article.get("source_id"),
        recent_tier1=recent_tier1,
    ):
        logger.info(
            f"Breaking (multi-source convergence): "
            f"{article.get('title', '')[:60]}"
        )
        return True

    # Signal 4: Very high relevance score (90+) from a Tier 1 source
    score = article.get("relevance_score") or 0
    tier = article.get("source_tier") or article.get("tier", 2)
    if score >= 90 and tier == 1:
        logger.info(
            f"Breaking (high score + Tier 1): "
            f"{article.get('title', '')[:60]}"
        )
        return True

    return False


def detect_breaking_batch(db=None) -> int:
    """Scan recent unsummarized articles and flag breaking news.

    Runs after scoring in the pipeline. Only checks articles from
    the last 6 hours that haven't been checked yet.

    Args:
        db: Optional database connection.

    Returns: Number of articles flagged as breaking.
    """
    def _do_detection(db):
        flagged = 0

        # Fetch recent Tier 1 articles for convergence analysis
        recent_tier1 = db.execute(
            f"""SELECT a.title, a.source_id
               FROM articles a
               LEFT JOIN sources s ON a.source_id = s.id
               WHERE s.tier = 1
                 AND a.scraped_at >= datetime('now', '-{_CONVERGENCE_WINDOW_HOURS} hours')
                 AND a.is_active = 1"""
        ).fetchall()
        recent_tier1_list = [dict(r) for r in recent_tier1]

        # Fetch articles to check (last 6h, not already breaking)
        articles = db.execute(
            """SELECT a.id, a.title, a.impact_level, a.source_id,
                      a.relevance_score,
                      s.slug AS source_slug, s.tier AS source_tier
               FROM articles a
               LEFT JOIN sources s ON a.source_id = s.id
               WHERE a.is_breaking = 0
                 AND a.scraped_at >= datetime('now', '-6 hours')
                 AND a.is_active = 1"""
        ).fetchall()

        for row in articles:
            article_data = dict(row)
            if detect_breaking(article_data, recent_tier1_list):
                db.execute(
                    "UPDATE articles SET is_breaking = 1 WHERE id = ?",
                    (row["id"],),
                )
                flagged += 1

        return flagged

    if db is not None:
        count = _do_detection(db)
    else:
        with get_db() as db:
            count = _do_detection(db)

    logger.info(f"Flagged {count} articles as breaking news")
    return count
