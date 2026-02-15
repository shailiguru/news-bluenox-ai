"""Scoring API endpoints for managing relevance scores."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter

from backend.database import get_db
from backend.scoring.engine import NewsRelevanceEngine

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/scoring", tags=["scoring"])


@router.post("/score-unscored")
def score_unscored() -> dict:
    """Score all articles that don't have scores yet."""
    engine = NewsRelevanceEngine()
    count = engine.score_unscored()
    return {"status": "completed", "scored": count}


@router.post("/recalculate")
def recalculate_all() -> dict:
    """Recalculate scores for ALL articles (e.g. after weight change)."""
    engine = NewsRelevanceEngine()
    count = engine.recalculate_all()
    return {"status": "completed", "recalculated": count}


@router.get("/weights")
def get_weights() -> dict:
    """Get current scoring weights."""
    with get_db() as db:
        row = db.execute(
            "SELECT value FROM settings WHERE key = 'relevance_score_weights'"
        ).fetchone()
    if row:
        return {"weights": json.loads(row["value"])}
    return {
        "weights": {
            "ai_pm_relevance": 0.25,
            "recency": 0.20,
            "source_authority": 0.15,
            "cross_source_coverage": 0.15,
            "domain_relevance": 0.15,
            "novelty": 0.10,
        }
    }


@router.put("/weights")
def update_weights(weights: dict) -> dict:
    """Update scoring weights. Expects {"weights": {...}}.

    Weights must sum to approximately 1.0.
    """
    new_weights = weights.get("weights", {})

    # Validate
    valid_keys = {
        "ai_pm_relevance", "recency", "source_authority",
        "cross_source_coverage", "domain_relevance", "novelty",
    }
    if not all(k in valid_keys for k in new_weights):
        return {"error": f"Invalid weight keys. Valid: {valid_keys}"}

    total = sum(new_weights.values())
    if abs(total - 1.0) > 0.05:
        return {"error": f"Weights must sum to ~1.0, got {total:.2f}"}

    with get_db() as db:
        db.execute(
            """INSERT INTO settings (key, value, updated_at)
               VALUES ('relevance_score_weights', ?, datetime('now'))
               ON CONFLICT(key) DO UPDATE
               SET value = ?, updated_at = datetime('now')""",
            (json.dumps(new_weights), json.dumps(new_weights)),
        )

    return {"status": "updated", "weights": new_weights}


@router.get("/stats")
def scoring_stats() -> dict:
    """Get scoring statistics."""
    with get_db() as db:
        total = db.execute(
            "SELECT COUNT(*) FROM articles WHERE is_active = 1"
        ).fetchone()[0]

        scored = db.execute(
            "SELECT COUNT(*) FROM article_scores"
        ).fetchone()[0]

        breaking = db.execute(
            "SELECT COUNT(*) FROM articles WHERE is_breaking = 1 AND is_active = 1"
        ).fetchone()[0]

        avg_score = db.execute(
            "SELECT AVG(total_score) FROM article_scores"
        ).fetchone()[0]

        # Score distribution
        high = db.execute(
            "SELECT COUNT(*) FROM article_scores WHERE total_score >= 70"
        ).fetchone()[0]
        medium = db.execute(
            "SELECT COUNT(*) FROM article_scores WHERE total_score >= 40 AND total_score < 70"
        ).fetchone()[0]
        low = db.execute(
            "SELECT COUNT(*) FROM article_scores WHERE total_score < 40"
        ).fetchone()[0]

    return {
        "total_articles": total,
        "scored_articles": scored,
        "unscored_articles": total - scored,
        "breaking_articles": breaking,
        "average_score": round(avg_score, 1) if avg_score else 0,
        "distribution": {
            "high_70_plus": high,
            "medium_40_to_70": medium,
            "low_under_40": low,
        },
    }


@router.get("/article/{article_id}")
def get_article_scores(article_id: int) -> dict:
    """Get detailed score breakdown for a specific article."""
    with get_db() as db:
        row = db.execute(
            """SELECT sc.*, a.title, a.ai_headline, a.is_breaking,
                      s.name AS source_name, s.tier AS source_tier
               FROM article_scores sc
               JOIN articles a ON sc.article_id = a.id
               LEFT JOIN sources s ON a.source_id = s.id
               WHERE sc.article_id = ?""",
            (article_id,),
        ).fetchone()

    if not row:
        return {"error": "Scores not found for this article"}

    return {
        "article_id": article_id,
        "title": row["title"],
        "ai_headline": row["ai_headline"],
        "source_name": row["source_name"],
        "source_tier": row["source_tier"],
        "is_breaking": bool(row["is_breaking"]),
        "total_score": row["total_score"],
        "breakdown": {
            "ai_pm_relevance": row["ai_pm_relevance"],
            "recency": row["recency"],
            "source_authority": row["source_authority"],
            "cross_source_coverage": row["cross_source_coverage"],
            "domain_relevance": row["domain_relevance"],
            "novelty": row["novelty"],
        },
        "scored_at": row["scored_at"],
    }
