"""News relevance scoring engine.

Scores articles across 6 dimensions with configurable weights.
All scoring is rule-based (no API calls, zero cost) — it leverages
the AI-assigned impact_level and categories from Phase 1 summarization.

Dimensions:
  - ai_pm_relevance  (25%) — Impact + categories + PM keywords
  - recency          (20%) — Exponential decay from publish time
  - source_authority  (15%) — Source tier (1/2/3)
  - cross_source_coverage (15%) — Multi-source convergence
  - domain_relevance  (15%) — AI/ML keyword density
  - novelty           (10%) — Primary source + announcement keywords
"""
from __future__ import annotations

import json
import logging

from backend.database import get_db
from backend.scoring.dimensions import (
    score_ai_pm_relevance,
    score_cross_source_coverage,
    score_domain_relevance,
    score_novelty,
    score_recency,
    score_source_authority,
)

logger = logging.getLogger(__name__)

# Default weights (must sum to 1.0)
_DEFAULT_WEIGHTS = {
    "ai_pm_relevance": 0.25,
    "recency": 0.20,
    "source_authority": 0.15,
    "cross_source_coverage": 0.15,
    "domain_relevance": 0.15,
    "novelty": 0.10,
}


class NewsRelevanceEngine:
    """Scores news articles for AI PM relevance."""

    def __init__(self):
        self.weights = self._load_weights()

    def _load_weights(self) -> dict[str, float]:
        """Load scoring weights from database settings."""
        try:
            with get_db() as db:
                row = db.execute(
                    "SELECT value FROM settings WHERE key = 'relevance_score_weights'"
                ).fetchone()
            if row:
                return json.loads(row["value"])
        except Exception as e:
            logger.warning(f"Failed to load weights from DB, using defaults: {e}")
        return _DEFAULT_WEIGHTS.copy()

    def score_article(
        self,
        article: dict,
        recent_articles: list[dict] | None = None,
    ) -> dict:
        """Score a single article across all 6 dimensions.

        Args:
            article: Dict with keys: title, summary, impact_level, topics,
                     published_at, scraped_at, source_tier, source_slug,
                     source_id, raw_content
            recent_articles: List of recent articles for cross-source scoring.
                           Each dict needs: title, source_id

        Returns:
            Dict with total_score (0-100) and per-dimension scores (0-100)
        """
        # Parse topics from JSON string if needed
        topics = article.get("topics")
        if isinstance(topics, str):
            try:
                topics = json.loads(topics)
            except (json.JSONDecodeError, TypeError):
                topics = []

        # Compute each dimension (0.0-1.0)
        dims = {
            "ai_pm_relevance": score_ai_pm_relevance(
                impact_level=article.get("impact_level"),
                categories=topics,
                title=article.get("title", ""),
                summary=article.get("summary"),
            ),
            "recency": score_recency(
                published_at=article.get("published_at"),
                scraped_at=article.get("scraped_at"),
            ),
            "source_authority": score_source_authority(
                tier=article.get("source_tier") or article.get("tier"),
            ),
            "cross_source_coverage": score_cross_source_coverage(
                title=article.get("title", ""),
                all_recent_articles=recent_articles or [],
                own_source_id=article.get("source_id"),
            ),
            "domain_relevance": score_domain_relevance(
                title=article.get("title", ""),
                content=article.get("raw_content") or article.get("summary"),
            ),
            "novelty": score_novelty(
                title=article.get("title", ""),
                source_slug=article.get("source_slug") or article.get("slug"),
                summary=article.get("summary"),
            ),
        }

        # Apply weighted aggregation
        w = self.weights
        total = sum(
            dims[dim] * w.get(dim, _DEFAULT_WEIGHTS.get(dim, 0))
            for dim in dims
        )

        # Scale to 0-100
        total_score = round(total * 100, 1)

        return {
            "total_score": total_score,
            "ai_pm_relevance": round(dims["ai_pm_relevance"] * 100, 1),
            "recency": round(dims["recency"] * 100, 1),
            "source_authority": round(dims["source_authority"] * 100, 1),
            "cross_source_coverage": round(dims["cross_source_coverage"] * 100, 1),
            "domain_relevance": round(dims["domain_relevance"] * 100, 1),
            "novelty": round(dims["novelty"] * 100, 1),
        }

    def score_unscored(self, db=None) -> int:
        """Score all articles that don't have scores yet.

        Args:
            db: Optional database connection. If None, creates one.

        Returns: Number of articles scored.
        """
        def _do_scoring(db):
            count = 0

            # Fetch recent articles for cross-source analysis (last 48h)
            recent = db.execute(
                """SELECT a.title, a.source_id
                   FROM articles a
                   WHERE a.scraped_at >= datetime('now', '-48 hours')
                     AND a.is_active = 1"""
            ).fetchall()
            recent_articles = [dict(r) for r in recent]

            # Fetch unscored articles
            rows = db.execute(
                """SELECT a.id, a.title, a.summary, a.impact_level, a.topics,
                          a.published_at, a.scraped_at, a.raw_content,
                          a.source_id,
                          s.tier AS source_tier, s.slug AS source_slug
                   FROM articles a
                   LEFT JOIN sources s ON a.source_id = s.id
                   LEFT JOIN article_scores sc ON a.id = sc.article_id
                   WHERE sc.id IS NULL AND a.is_active = 1"""
            ).fetchall()

            for row in rows:
                article_data = dict(row)
                scores = self.score_article(article_data, recent_articles)

                # Insert into article_scores
                db.execute(
                    """INSERT INTO article_scores
                       (article_id, total_score, ai_pm_relevance, recency,
                        source_authority, cross_source_coverage,
                        domain_relevance, novelty)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        row["id"],
                        scores["total_score"],
                        scores["ai_pm_relevance"],
                        scores["recency"],
                        scores["source_authority"],
                        scores["cross_source_coverage"],
                        scores["domain_relevance"],
                        scores["novelty"],
                    ),
                )

                # Also update the relevance_score on the articles table
                db.execute(
                    "UPDATE articles SET relevance_score = ? WHERE id = ?",
                    (scores["total_score"], row["id"]),
                )

                count += 1

            return count

        if db is not None:
            count = _do_scoring(db)
        else:
            with get_db() as db:
                count = _do_scoring(db)

        logger.info(f"Scored {count} unscored articles")
        return count

    def recalculate_all(self) -> int:
        """Re-score ALL articles (e.g. after weight change).

        Returns: Number of articles re-scored.
        """
        # Reload weights in case they changed
        self.weights = self._load_weights()

        count = 0
        with get_db() as db:
            # Clear existing scores
            db.execute("DELETE FROM article_scores")

            # Fetch all active articles
            recent = db.execute(
                """SELECT a.title, a.source_id
                   FROM articles a
                   WHERE a.scraped_at >= datetime('now', '-48 hours')
                     AND a.is_active = 1"""
            ).fetchall()
            recent_articles = [dict(r) for r in recent]

            rows = db.execute(
                """SELECT a.id, a.title, a.summary, a.impact_level, a.topics,
                          a.published_at, a.scraped_at, a.raw_content,
                          a.source_id,
                          s.tier AS source_tier, s.slug AS source_slug
                   FROM articles a
                   LEFT JOIN sources s ON a.source_id = s.id
                   WHERE a.is_active = 1"""
            ).fetchall()

            for row in rows:
                article_data = dict(row)
                scores = self.score_article(article_data, recent_articles)

                db.execute(
                    """INSERT INTO article_scores
                       (article_id, total_score, ai_pm_relevance, recency,
                        source_authority, cross_source_coverage,
                        domain_relevance, novelty)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        row["id"],
                        scores["total_score"],
                        scores["ai_pm_relevance"],
                        scores["recency"],
                        scores["source_authority"],
                        scores["cross_source_coverage"],
                        scores["domain_relevance"],
                        scores["novelty"],
                    ),
                )

                db.execute(
                    "UPDATE articles SET relevance_score = ? WHERE id = ?",
                    (scores["total_score"], row["id"]),
                )

                count += 1

        logger.info(f"Recalculated scores for {count} articles")
        return count
