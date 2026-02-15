"""Pipeline orchestrator for scheduled runs (called by GitHub Actions cron)."""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone

from backend.database import get_db, init_db
from backend.scrapers.html import HTMLArticleScraper
from backend.scrapers.rss import RSSFeedScraper
from backend.scoring.breaking import detect_breaking_batch
from backend.scoring.engine import NewsRelevanceEngine
from backend.services.email import send_breaking_alert
from backend.services.summarizer import summarize_article

logger = logging.getLogger(__name__)


def _update_setting(db, key: str, value: str) -> None:
    db.execute(
        """INSERT INTO settings (key, value, updated_at)
           VALUES (?, ?, datetime('now'))
           ON CONFLICT(key) DO UPDATE SET value = ?, updated_at = datetime('now')""",
        (key, value, value),
    )


def run_scheduled_scrape(run_type: str = "scheduled") -> dict:
    """Full pipeline: scrape -> enrich -> summarize -> score -> detect breaking -> alert."""
    init_db()

    start = time.time()
    total_new = 0
    total_summarized = 0
    total_scored = 0
    total_breaking = 0
    errors: list[str] = []

    rss_scraper = RSSFeedScraper()
    html_scraper = HTMLArticleScraper()

    try:
        with get_db() as db:
            # Log scrape run
            db.execute(
                "INSERT INTO scrape_runs (run_type, started_at) VALUES (?, ?)",
                (run_type, datetime.now(timezone.utc).isoformat()),
            )
            run_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

            sources = db.execute(
                "SELECT * FROM sources WHERE is_active = 1"
            ).fetchall()

            # ── Step 1: Scrape all active sources ──
            for source in sources:
                source_dict = dict(source)
                method = source_dict["scrape_method"]

                if method == "rss":
                    report = rss_scraper.scrape_source(
                        source_dict["id"], source_dict, db
                    )
                elif method == "html":
                    report = html_scraper.scrape_source(
                        source_dict["id"], source_dict, db
                    )
                else:
                    continue

                total_new += report.new_articles
                errors.extend(report.errors)
                logger.info(
                    f"[{source_dict['name']}] new={report.new_articles} "
                    f"dupes={report.skipped_duplicates}"
                )

            # ── Step 2: Fetch content for HTML-sourced articles ──
            no_content = db.execute(
                """SELECT a.id, a.url FROM articles a
                   LEFT JOIN sources s ON a.source_id = s.id
                   WHERE (a.raw_content IS NULL OR a.raw_content = '')
                     AND a.summary IS NULL
                     AND s.scrape_method = 'html'
                   ORDER BY s.tier ASC,
                            COALESCE(a.published_at, a.scraped_at) DESC
                   LIMIT 20"""
            ).fetchall()

            for row in no_content:
                content = html_scraper.fetch_article_content(row["url"])
                if content:
                    db.execute(
                        "UPDATE articles SET raw_content = ? WHERE id = ?",
                        (content, row["id"]),
                    )

            # ── Step 3: Prioritized summarization ──
            # Budget: 30 articles/run * 3 runs/day = 90/day ≈ $0.54/day
            SUMMARY_LIMIT = 30

            unsummarized = db.execute(
                """SELECT a.id, a.title, a.raw_content, s.name AS source_name,
                          s.tier
                   FROM articles a
                   LEFT JOIN sources s ON a.source_id = s.id
                   WHERE a.summary IS NULL
                     AND a.raw_content IS NOT NULL
                     AND length(a.raw_content) > 100
                   ORDER BY s.tier ASC,
                            COALESCE(a.published_at, a.scraped_at) DESC
                   LIMIT ?""",
                (SUMMARY_LIMIT,),
            ).fetchall()

            for row in unsummarized:
                try:
                    result = summarize_article(
                        title=row["title"],
                        content=row["raw_content"],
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
                            row["id"],
                        ),
                    )
                    total_summarized += 1
                    logger.info(
                        f"  Summarized [T{row['tier']}]: {row['title'][:60]}"
                    )
                    time.sleep(1)  # Rate limiting
                except Exception as e:
                    msg = f"Summarize '{row['title'][:50]}': {e}"
                    logger.error(msg)
                    errors.append(msg)

            # ── Step 4: Score all unscored articles ──
            try:
                engine = NewsRelevanceEngine()
                total_scored = engine.score_unscored(db=db)
                logger.info(f"  Scored {total_scored} articles")
            except Exception as e:
                msg = f"Scoring error: {e}"
                logger.error(msg)
                errors.append(msg)

            # ── Step 5: Detect breaking news ──
            try:
                total_breaking = detect_breaking_batch(db=db)
                logger.info(f"  Flagged {total_breaking} breaking articles")
            except Exception as e:
                msg = f"Breaking detection error: {e}"
                logger.error(msg)
                errors.append(msg)

            # ── Step 6: Send breaking news alerts ──
            try:
                breaking_articles = db.execute(
                    """SELECT a.*, s.name AS source_name, s.slug AS source_slug
                       FROM articles a
                       LEFT JOIN sources s ON a.source_id = s.id
                       WHERE a.is_breaking = 1
                         AND a.scraped_at >= datetime('now', '-1 hour')
                         AND a.id NOT IN (
                             SELECT article_id FROM alerts
                             WHERE alert_type = 'breaking'
                         )
                       ORDER BY a.relevance_score DESC
                       LIMIT 3"""
                ).fetchall()

                for article_row in breaking_articles:
                    article_data = dict(article_row)
                    sent = send_breaking_alert(article_data)
                    if sent:
                        logger.info(
                            f"  Alert sent for: {article_data['title'][:60]}"
                        )
            except Exception as e:
                msg = f"Alert error: {e}"
                logger.error(msg)
                errors.append(msg)

            # ── Step 7: Update metadata ──
            now_str = datetime.now(timezone.utc).isoformat()
            _update_setting(db, "last_scrape_time", now_str)
            _update_setting(db, "last_scrape_new_articles", str(total_new))
            _update_setting(db, "last_scrape_errors",
                            "; ".join(errors[:10]) if errors else "")

            # Update scrape run record
            elapsed = round(time.time() - start, 2)
            db.execute(
                """UPDATE scrape_runs
                   SET completed_at = ?, articles_new = ?,
                       articles_summarized = ?, errors = ?,
                       duration_seconds = ?
                   WHERE id = ?""",
                (
                    now_str,
                    total_new,
                    total_summarized,
                    json.dumps(errors[:20]) if errors else None,
                    elapsed,
                    run_id,
                ),
            )

    finally:
        rss_scraper.close()
        html_scraper.close()

    elapsed = round(time.time() - start, 2)
    logger.info(
        f"Scheduled scrape done: {total_new} new, {total_summarized} summarized, "
        f"{total_scored} scored, {total_breaking} breaking in {elapsed}s"
    )
    return {
        "new_articles": total_new,
        "summarized": total_summarized,
        "scored": total_scored,
        "breaking": total_breaking,
        "errors": errors,
        "duration_seconds": elapsed,
    }


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    result = run_scheduled_scrape()
    print(f"Done: {result}")
