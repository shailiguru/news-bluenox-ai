from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Query

from backend.database import get_db
from backend.models import ArticleResponse, ArticleScoreBreakdown

router = APIRouter(prefix="/api/articles", tags=["articles"])

# SQL fragment for joining score breakdown into article queries
_SCORE_JOIN = """
    LEFT JOIN article_scores sc ON a.id = sc.article_id"""

_SCORE_COLUMNS = """,
    sc.total_score AS sc_total,
    sc.ai_pm_relevance AS sc_ai_pm,
    sc.recency AS sc_recency,
    sc.source_authority AS sc_authority,
    sc.cross_source_coverage AS sc_cross,
    sc.domain_relevance AS sc_domain,
    sc.novelty AS sc_novelty"""


def _row_to_article(r) -> dict:
    """Convert a DB row (with source + scores JOIN) to ArticleResponse dict."""
    topics = None
    if r["topics"]:
        try:
            topics = json.loads(r["topics"])
        except (json.JSONDecodeError, TypeError):
            pass

    # Build score breakdown if available
    score_breakdown = None
    try:
        if r["sc_total"] is not None:
            score_breakdown = ArticleScoreBreakdown(
                ai_pm_relevance=r["sc_ai_pm"],
                recency=r["sc_recency"],
                source_authority=r["sc_authority"],
                cross_source_coverage=r["sc_cross"],
                domain_relevance=r["sc_domain"],
                novelty=r["sc_novelty"],
            )
    except (IndexError, KeyError):
        pass

    return ArticleResponse(
        id=r["id"],
        external_id=r["external_id"],
        source_id=r["source_id"],
        source_name=r["source_name"],
        source_tier=r["source_tier"],
        title=r["title"],
        url=r["url"],
        author=r["author"],
        published_at=r["published_at"],
        scraped_at=r["scraped_at"],
        ai_headline=r["ai_headline"],
        summary=r["summary"],
        ai_key_takeaway=r["ai_key_takeaway"],
        impact_level=r["impact_level"],
        topics=topics,
        is_breaking=bool(r["is_breaking"]),
        relevance_score=r["relevance_score"],
        score_breakdown=score_breakdown,
    ).model_dump()


@router.get("")
def list_articles(
    source: Optional[str] = Query(None, description="Filter by source slug"),
    topic: Optional[str] = Query(None, description="Filter by topic/category"),
    tier: Optional[int] = Query(None, description="Filter by source tier (1, 2, 3)"),
    impact: Optional[str] = Query(None, description="Filter by impact level"),
    is_breaking: Optional[bool] = Query(None, description="Filter breaking news"),
    summarized_only: Optional[bool] = Query(None, description="Only show summarized articles"),
    score_min: Optional[float] = Query(None, description="Minimum relevance score"),
    search: Optional[str] = Query(None, description="Search title and summary"),
    sort_by: str = Query("date", pattern="^(score|date|source)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(30, ge=1, le=100),
) -> dict:
    with get_db() as db:
        conditions = ["a.is_active = 1"]
        params: list = []

        if source:
            conditions.append("s.slug = ?")
            params.append(source)
        if topic:
            conditions.append("a.topics LIKE ?")
            params.append(f'%"{topic}"%')
        if tier is not None:
            conditions.append("s.tier = ?")
            params.append(tier)
        if impact:
            conditions.append("a.impact_level = ?")
            params.append(impact)
        if is_breaking is not None:
            conditions.append("a.is_breaking = ?")
            params.append(1 if is_breaking else 0)
        if summarized_only:
            conditions.append("a.summary IS NOT NULL AND a.summary != ''")
        if score_min is not None:
            conditions.append("COALESCE(a.relevance_score, 0) >= ?")
            params.append(score_min)
        if search:
            conditions.append("(a.title LIKE ? OR a.summary LIKE ? OR a.ai_headline LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])

        where = " AND ".join(conditions)

        order_map = {
            "score": "COALESCE(a.relevance_score, 0)",
            "date": "COALESCE(a.published_at, a.scraped_at)",
            "source": "s.name",
        }
        order_col = order_map.get(sort_by, "COALESCE(a.published_at, a.scraped_at)")
        order = f"{order_col} {sort_order.upper()}"

        count_sql = f"""
            SELECT COUNT(*) FROM articles a
            LEFT JOIN sources s ON a.source_id = s.id
            WHERE {where}"""
        total = db.execute(count_sql, params).fetchone()[0]

        offset = (page - 1) * per_page
        sql = f"""
            SELECT a.*, s.name AS source_name, s.tier AS source_tier
                {_SCORE_COLUMNS}
            FROM articles a
            LEFT JOIN sources s ON a.source_id = s.id
            {_SCORE_JOIN}
            WHERE {where}
            ORDER BY {order}
            LIMIT ? OFFSET ?"""
        rows = db.execute(sql, params + [per_page, offset]).fetchall()

        return {
            "articles": [_row_to_article(r) for r in rows],
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": max(1, (total + per_page - 1) // per_page),
        }


@router.get("/categories")
def list_categories() -> dict:
    """List all category tags with article counts."""
    with get_db() as db:
        rows = db.execute(
            "SELECT topics FROM articles WHERE topics IS NOT NULL AND is_active = 1"
        ).fetchall()

    counts: dict[str, int] = {}
    for row in rows:
        try:
            topics = json.loads(row["topics"])
            for topic in topics:
                counts[topic] = counts.get(topic, 0) + 1
        except (json.JSONDecodeError, TypeError):
            pass

    sorted_categories = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    return {"categories": [{"name": k, "count": v} for k, v in sorted_categories]}


@router.get("/breaking")
def get_breaking() -> dict:
    """Get breaking news from the last 6 hours."""
    with get_db() as db:
        rows = db.execute(
            f"""SELECT a.*, s.name AS source_name, s.tier AS source_tier
                {_SCORE_COLUMNS}
            FROM articles a
            LEFT JOIN sources s ON a.source_id = s.id
            {_SCORE_JOIN}
            WHERE a.is_breaking = 1
              AND a.scraped_at >= datetime('now', '-6 hours')
              AND a.is_active = 1
            ORDER BY a.relevance_score DESC
            LIMIT 10"""
        ).fetchall()

    return {
        "breaking": [_row_to_article(r) for r in rows],
        "count": len(rows),
    }


@router.post("/{article_id}/summarize")
def summarize_single(article_id: int) -> dict:
    """Summarize a single article on demand."""
    from backend.scoring.engine import NewsRelevanceEngine
    from backend.services.summarizer import summarize_article

    with get_db() as db:
        row = db.execute(
            """SELECT a.id, a.title, a.raw_content, a.summary,
                      s.name AS source_name
               FROM articles a
               LEFT JOIN sources s ON a.source_id = s.id
               WHERE a.id = ?""",
            (article_id,),
        ).fetchone()

        if not row:
            return {"error": "Article not found"}

        if row["summary"]:
            return {"status": "already_summarized", "article_id": article_id}

        content = row["raw_content"] or row["title"]
        if len(content) < 20:
            return {"error": "Not enough content to summarize"}

        result = summarize_article(
            title=row["title"],
            content=content,
            source_name=row["source_name"] or "",
        )

        db.execute(
            """UPDATE articles
               SET ai_headline = ?,
                   summary = ?,
                   ai_key_takeaway = ?,
                   impact_level = ?,
                   topics = ?
               WHERE id = ?""",
            (
                result.get("headline", ""),
                result.get("summary", ""),
                result.get("key_takeaway", ""),
                result.get("impact_level", "Medium"),
                json.dumps(result.get("categories", [])),
                article_id,
            ),
        )

        # Re-score this article
        try:
            engine = NewsRelevanceEngine()
            # Delete old score if exists
            db.execute(
                "DELETE FROM article_scores WHERE article_id = ?",
                (article_id,),
            )
            # Fetch updated article for scoring
            updated = db.execute(
                """SELECT a.id, a.title, a.summary, a.impact_level, a.topics,
                          a.published_at, a.scraped_at, a.raw_content,
                          a.source_id,
                          s.tier AS source_tier, s.slug AS source_slug
                   FROM articles a
                   LEFT JOIN sources s ON a.source_id = s.id
                   WHERE a.id = ?""",
                (article_id,),
            ).fetchone()

            if updated:
                recent = db.execute(
                    """SELECT a.title, a.source_id
                       FROM articles a
                       WHERE a.scraped_at >= datetime('now', '-48 hours')
                         AND a.is_active = 1"""
                ).fetchall()
                recent_list = [dict(r) for r in recent]

                scores = engine.score_article(dict(updated), recent_list)
                db.execute(
                    """INSERT INTO article_scores
                       (article_id, total_score, ai_pm_relevance, recency,
                        source_authority, cross_source_coverage,
                        domain_relevance, novelty)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        article_id,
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
                    (scores["total_score"], article_id),
                )
        except Exception:
            pass  # Scoring failure shouldn't block summarization

    return {
        "status": "summarized",
        "article_id": article_id,
        "headline": result.get("headline", ""),
        "summary": result.get("summary", ""),
        "impact_level": result.get("impact_level", ""),
    }


@router.post("/{article_id}/generate-linkedin")
def generate_linkedin(article_id: int) -> dict:
    """Generate a LinkedIn post from a summarized article."""
    from backend.services.content_generator import generate_linkedin_post

    with get_db() as db:
        row = db.execute(
            """SELECT a.id, a.ai_headline, a.title, a.summary,
                      a.ai_key_takeaway, s.name AS source_name
               FROM articles a
               LEFT JOIN sources s ON a.source_id = s.id
               WHERE a.id = ?""",
            (article_id,),
        ).fetchone()

    if not row:
        return {"error": "Article not found"}
    if not row["summary"]:
        return {"error": "Article must be summarized first"}

    result = generate_linkedin_post(
        article_id=article_id,
        headline=row["ai_headline"] or row["title"],
        summary=row["summary"],
        key_takeaway=row["ai_key_takeaway"] or "",
        source_name=row["source_name"] or "",
    )

    if "error" in result:
        return {"error": result["error"]}

    return {
        "status": "generated",
        "format": "linkedin",
        "content": result["content"],
        "draft_id": result["draft_id"],
    }


@router.post("/{article_id}/generate-newsletter")
def generate_newsletter(article_id: int) -> dict:
    """Generate a newsletter draft from a summarized article."""
    from backend.services.content_generator import generate_newsletter_draft

    with get_db() as db:
        row = db.execute(
            """SELECT a.id, a.ai_headline, a.title, a.summary,
                      a.ai_key_takeaway, a.raw_content,
                      s.name AS source_name
               FROM articles a
               LEFT JOIN sources s ON a.source_id = s.id
               WHERE a.id = ?""",
            (article_id,),
        ).fetchone()

    if not row:
        return {"error": "Article not found"}
    if not row["summary"]:
        return {"error": "Article must be summarized first"}

    result = generate_newsletter_draft(
        article_id=article_id,
        headline=row["ai_headline"] or row["title"],
        summary=row["summary"],
        key_takeaway=row["ai_key_takeaway"] or "",
        source_name=row["source_name"] or "",
        raw_content=row["raw_content"] or "",
    )

    if "error" in result:
        return {"error": result["error"]}

    return {
        "status": "generated",
        "format": "newsletter",
        "content": result["content"],
        "draft_id": result["draft_id"],
    }


@router.get("/{article_id}")
def get_article(article_id: int) -> dict:
    with get_db() as db:
        row = db.execute(
            f"""SELECT a.*, s.name AS source_name, s.tier AS source_tier
                {_SCORE_COLUMNS}
            FROM articles a
            LEFT JOIN sources s ON a.source_id = s.id
            {_SCORE_JOIN}
            WHERE a.id = ?""",
            (article_id,),
        ).fetchone()
        if not row:
            return {"error": "Article not found"}
        return _row_to_article(row)
