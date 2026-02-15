"""Email alert service using Resend.

Sends breaking news alerts and daily digests to the configured email.
Rate limited to max 3 emails per day to avoid spam.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from backend.config import settings
from backend.database import get_db

logger = logging.getLogger(__name__)


def _get_resend_client():
    """Lazy init Resend client."""
    if not settings.resend_api_key:
        raise RuntimeError("RESEND_API_KEY not configured")
    import resend

    resend.api_key = settings.resend_api_key
    return resend


def _get_alert_email() -> str:
    """Get the configured alert email from settings."""
    with get_db() as db:
        row = db.execute(
            "SELECT value FROM settings WHERE key = 'alert_email'"
        ).fetchone()
    email = row["value"] if row else ""
    return email or settings.alert_email


def _check_daily_limit(db) -> bool:
    """Check if we've hit the daily email limit (max 3/day).

    Also resets the counter if it's a new day.
    Returns True if we can send, False if limit reached.
    """
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Check if we need to reset the counter (new day)
    reset_row = db.execute(
        "SELECT value FROM settings WHERE key = 'alerts_reset_date'"
    ).fetchone()
    reset_date = reset_row["value"] if reset_row else ""

    if reset_date != today:
        # New day — reset counter
        db.execute(
            """INSERT INTO settings (key, value, updated_at)
               VALUES ('alerts_reset_date', ?, datetime('now'))
               ON CONFLICT(key) DO UPDATE SET value = ?, updated_at = datetime('now')""",
            (today, today),
        )
        db.execute(
            """INSERT INTO settings (key, value, updated_at)
               VALUES ('alerts_sent_today', '0', datetime('now'))
               ON CONFLICT(key) DO UPDATE SET value = '0', updated_at = datetime('now')""",
        )
        return True

    # Check current count
    count_row = db.execute(
        "SELECT value FROM settings WHERE key = 'alerts_sent_today'"
    ).fetchone()
    sent_today = int(count_row["value"]) if count_row else 0

    max_row = db.execute(
        "SELECT value FROM settings WHERE key = 'alert_max_per_day'"
    ).fetchone()
    max_per_day = int(max_row["value"]) if max_row else 3

    return sent_today < max_per_day


def _increment_alert_count(db) -> None:
    """Increment the daily alert counter."""
    db.execute(
        """UPDATE settings
           SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT),
               updated_at = datetime('now')
           WHERE key = 'alerts_sent_today'"""
    )


def _log_alert(db, article_id: int, alert_type: str, subject: str, body: str) -> None:
    """Log the alert to the alerts table."""
    db.execute(
        """INSERT INTO alerts (article_id, alert_type, email_subject, email_body)
           VALUES (?, ?, ?, ?)""",
        (article_id, alert_type, subject, body),
    )


def send_test_email(to: str) -> None:
    """Send a test notification email."""
    resend = _get_resend_client()
    resend.Emails.send(
        {
            "from": "AI News <news@bluenox.ai>",
            "to": [to],
            "subject": "Test Notification from AI News Aggregator",
            "html": """
            <div style="font-family: -apple-system, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #1a1a1a;">AI News Alert Test</h2>
                <p>This is a test email from your AI news aggregator at news.bluenox.ai.</p>
                <p>If you received this, breaking news alerts are working correctly!</p>
                <hr style="border: none; border-top: 1px solid #e5e5e5; margin: 20px 0;">
                <p style="color: #666; font-size: 12px;">Sent from news.bluenox.ai</p>
            </div>
            """,
        }
    )
    logger.info(f"Test email sent to {to}")


def send_breaking_alert(article: dict, to: str | None = None) -> bool:
    """Send a breaking news alert email.

    Args:
        article: Dict with title, ai_headline, summary, ai_key_takeaway,
                url, impact_level, source_name, relevance_score, topics
        to: Email recipient. If None, uses configured alert_email.

    Returns: True if sent, False if skipped (limit, no email, etc.)
    """
    recipient = to or _get_alert_email()
    if not recipient:
        logger.warning("No alert email configured, skipping breaking alert")
        return False

    with get_db() as db:
        if not _check_daily_limit(db):
            logger.info("Daily alert limit reached, skipping")
            return False

        try:
            resend = _get_resend_client()

            headline = article.get("ai_headline") or article.get("title", "")
            score = article.get("relevance_score", 0)
            score_color = "#ef4444" if score >= 80 else "#eab308" if score >= 60 else "#6b7280"
            impact = article.get("impact_level", "High")
            impact_color = "#ef4444" if impact == "Breaking" else "#f59e0b" if impact == "High" else "#3b82f6"

            # Topic tags
            topics = article.get("topics")
            if isinstance(topics, str):
                try:
                    topics = json.loads(topics)
                except (json.JSONDecodeError, TypeError):
                    topics = []
            topic_tags = ""
            if topics:
                topic_tags = " ".join(
                    f'<span style="background: #f1f5f9; color: #475569; '
                    f'padding: 2px 8px; border-radius: 10px; font-size: 12px; '
                    f'margin-right: 4px;">{t}</span>'
                    for t in (topics or [])[:4]
                )

            subject = f"Breaking: {headline[:80]}"

            body = f"""
            <div style="font-family: -apple-system, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: #fef2f2; border-left: 4px solid #ef4444; padding: 12px 16px; margin-bottom: 16px;">
                    <span style="color: #ef4444; font-weight: bold; font-size: 13px;">BREAKING NEWS</span>
                </div>

                <h2 style="color: #1a1a1a; margin: 0 0 12px 0; line-height: 1.3;">
                    {headline}
                </h2>

                <p style="color: #666; font-size: 13px; margin: 0 0 16px 0;">
                    {article.get('source_name', 'Unknown Source')}
                    &middot;
                    <span style="background: {impact_color}; color: white; padding: 2px 8px; border-radius: 10px; font-size: 11px;">
                        {impact}
                    </span>
                    &middot;
                    <span style="color: {score_color}; font-weight: bold;">{score:.0f}% relevant</span>
                </p>

                <div style="background: #f9fafb; border-radius: 8px; padding: 16px; margin: 16px 0;">
                    <p style="margin: 0 0 12px 0; color: #1a1a1a;">
                        <strong>What happened:</strong> {article.get('summary', '')}
                    </p>
                    <p style="margin: 0; color: #1a1a1a;">
                        <strong>Why it matters for AI PMs:</strong> {article.get('ai_key_takeaway', '')}
                    </p>
                </div>

                <div style="margin: 12px 0;">
                    {topic_tags}
                </div>

                <a href="{article.get('url', '#')}"
                   style="display: inline-block; margin-top: 12px; background: #2563eb;
                          color: white; padding: 10px 24px; border-radius: 6px;
                          text-decoration: none; font-weight: 500;">
                    Read Full Article
                </a>

                <hr style="border: none; border-top: 1px solid #e5e5e5; margin: 24px 0;">
                <p style="color: #999; font-size: 11px;">
                    Sent from <a href="https://news.bluenox.ai" style="color: #2563eb;">news.bluenox.ai</a>
                    &middot; AI News Aggregator for Product Managers
                </p>
            </div>
            """

            resend.Emails.send(
                {
                    "from": "AI News <news@bluenox.ai>",
                    "to": [recipient],
                    "subject": subject,
                    "html": body,
                }
            )

            _increment_alert_count(db)
            _log_alert(db, article.get("id", 0), "breaking", subject, body)

            logger.info(f"Breaking alert sent: {headline[:60]} -> {recipient}")
            return True

        except Exception as e:
            logger.error(f"Failed to send breaking alert: {e}")
            return False


def send_daily_digest(articles: list[dict], to: str | None = None) -> bool:
    """Send a daily digest email with top articles.

    Args:
        articles: List of top articles (already sorted by score).
        to: Email recipient.

    Returns: True if sent, False if skipped.
    """
    recipient = to or _get_alert_email()
    if not recipient:
        logger.warning("No alert email configured, skipping digest")
        return False

    if not articles:
        logger.info("No articles for daily digest, skipping")
        return False

    with get_db() as db:
        if not _check_daily_limit(db):
            logger.info("Daily alert limit reached, skipping digest")
            return False

        try:
            resend = _get_resend_client()

            # Build article rows
            article_rows = ""
            for i, a in enumerate(articles[:10], 1):
                score = a.get("relevance_score", 0)
                score_color = "#22c55e" if score >= 80 else "#eab308" if score >= 60 else "#6b7280"
                impact = a.get("impact_level", "")
                impact_badge = ""
                if impact in ("High", "Breaking"):
                    badge_color = "#ef4444" if impact == "Breaking" else "#f59e0b"
                    impact_badge = (
                        f'<span style="background: {badge_color}; color: white; '
                        f'padding: 1px 6px; border-radius: 8px; font-size: 10px; '
                        f'margin-left: 4px;">{impact}</span>'
                    )

                headline = a.get("ai_headline") or a.get("title", "")
                article_rows += f"""
                <tr>
                    <td style="padding: 10px 8px; border-bottom: 1px solid #f1f5f9; vertical-align: top; width: 24px; color: #9ca3af; font-size: 13px;">
                        {i}.
                    </td>
                    <td style="padding: 10px 8px; border-bottom: 1px solid #f1f5f9;">
                        <a href="{a.get('url', '#')}" style="color: #1a1a1a; text-decoration: none; font-weight: 500; font-size: 14px;">
                            {headline[:100]}
                        </a>
                        {impact_badge}
                        <br>
                        <span style="color: #9ca3af; font-size: 12px;">
                            {a.get('source_name', '')}
                        </span>
                    </td>
                    <td style="padding: 10px 8px; border-bottom: 1px solid #f1f5f9; text-align: center; vertical-align: top;">
                        <span style="color: {score_color}; font-weight: bold; font-size: 14px;">
                            {score:.0f}
                        </span>
                    </td>
                </tr>
                """

            # Count breaking news
            breaking_count = sum(
                1 for a in articles if a.get("is_breaking") or a.get("impact_level") == "Breaking"
            )
            breaking_line = ""
            if breaking_count > 0:
                breaking_line = (
                    f'<p style="color: #ef4444; font-weight: 600; margin: 0 0 8px 0;">'
                    f'{breaking_count} breaking {"story" if breaking_count == 1 else "stories"} today</p>'
                )

            subject = f"AI News Digest: {len(articles)} top stories"
            if breaking_count:
                subject = f"AI News Digest: {breaking_count} breaking + {len(articles) - breaking_count} more"

            body = f"""
            <div style="font-family: -apple-system, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #1a1a1a; margin: 0 0 4px 0;">AI News Daily Digest</h2>
                <p style="color: #666; margin: 0 0 16px 0; font-size: 13px;">
                    Top {len(articles[:10])} stories for AI Product Managers
                </p>

                {breaking_line}

                <table style="width: 100%; border-collapse: collapse; margin: 8px 0;">
                    <tr style="background: #f9fafb;">
                        <th style="padding: 6px 8px; text-align: left; font-size: 11px; color: #9ca3af;"></th>
                        <th style="padding: 6px 8px; text-align: left; font-size: 11px; color: #9ca3af;">STORY</th>
                        <th style="padding: 6px 8px; text-align: center; font-size: 11px; color: #9ca3af;">SCORE</th>
                    </tr>
                    {article_rows}
                </table>

                <a href="https://news.bluenox.ai"
                   style="display: inline-block; margin-top: 16px; background: #2563eb;
                          color: white; padding: 10px 24px; border-radius: 6px;
                          text-decoration: none; font-weight: 500;">
                    View All Stories
                </a>

                <hr style="border: none; border-top: 1px solid #e5e5e5; margin: 24px 0;">
                <p style="color: #999; font-size: 11px;">
                    Sent from <a href="https://news.bluenox.ai" style="color: #2563eb;">news.bluenox.ai</a>
                    &middot; AI News Aggregator for Product Managers
                </p>
            </div>
            """

            resend.Emails.send(
                {
                    "from": "AI News <news@bluenox.ai>",
                    "to": [recipient],
                    "subject": subject,
                    "html": body,
                }
            )

            _increment_alert_count(db)
            _log_alert(db, 0, "digest", subject, body)

            logger.info(f"Daily digest sent with {len(articles[:10])} articles -> {recipient}")
            return True

        except Exception as e:
            logger.error(f"Failed to send daily digest: {e}")
            return False
