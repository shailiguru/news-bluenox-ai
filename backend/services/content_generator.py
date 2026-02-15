"""On-demand content generation for LinkedIn posts and newsletter drafts."""

from __future__ import annotations

import json
import logging
import time
from typing import Optional

import anthropic

from backend.config import settings
from backend.database import get_db

logger = logging.getLogger(__name__)

# Reuse the singleton client from summarizer
_client: Optional[anthropic.Anthropic] = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        if not settings.anthropic_api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not configured")
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    return _client


# ── LinkedIn Post ──────────────────────────────────────────

LINKEDIN_SYSTEM_PROMPT = """You are an AI Product Manager writing a LinkedIn post about an AI industry development.

Write in first-person, professional but conversational tone. Structure:
1. Hook — a punchy opening line that grabs attention (question or bold statement)
2. Context — what happened, 1-2 sentences
3. Insight — why this matters for AI product teams, 2-3 sentences
4. Takeaway — one actionable insight or question for the reader
5. Hashtags — 3-5 relevant hashtags

Keep it under 150 words (excluding hashtags). No emojis in the hook. Use line breaks for readability.
Write the post directly — no JSON, no markdown fences, just the post text."""

LINKEDIN_USER_TEMPLATE = """Write a LinkedIn post about this AI news story.

Headline: {headline}
Summary: {summary}
Key takeaway: {key_takeaway}
Source: {source}

Write the post directly. No JSON wrapping."""


def generate_linkedin_post(
    article_id: int,
    headline: str,
    summary: str,
    key_takeaway: str,
    source_name: str,
) -> dict:
    """Generate a LinkedIn post for a summarized article.

    Returns dict with: content, draft_id.
    Cost: ~$0.004/post with claude-sonnet-4-20250514.
    """
    client = _get_client()

    prompt = LINKEDIN_USER_TEMPLATE.format(
        headline=headline,
        summary=summary,
        key_takeaway=key_takeaway or "",
        source=source_name or "",
    )

    try:
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=400,
            system=LINKEDIN_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        content = response.content[0].text.strip()

        # Save to content_drafts
        with get_db() as db:
            cursor = db.execute(
                """INSERT INTO content_drafts (article_ids, format, generated_content)
                   VALUES (?, 'linkedin', ?)""",
                (str(article_id), content),
            )
            draft_id = cursor.lastrowid

        return {"content": content, "draft_id": draft_id}

    except anthropic.RateLimitError:
        logger.warning("Rate limited by Claude API, backing off 30s")
        time.sleep(30)
        return generate_linkedin_post(
            article_id, headline, summary, key_takeaway, source_name
        )
    except Exception as e:
        logger.error(f"LinkedIn generation failed for article {article_id}: {e}")
        return {"error": str(e)}


# ── Newsletter Draft ───────────────────────────────────────

NEWSLETTER_SYSTEM_PROMPT = """You are writing a newsletter section about an AI industry development for an audience of AI Product Managers.

Write in analytical, insightful tone. Structure:
1. Title — a compelling section heading
2. What happened — 2-3 sentences on the news
3. Why it matters — 3-4 sentences on implications for AI product teams. Think about: strategy, competitive landscape, product decisions, technical trade-offs, market shifts
4. What to watch — 1-2 sentences on follow-up signals or next steps to monitor
5. The bottom line — one sentence summary

Target ~250-300 words. Use subheadings with **bold** markdown formatting.
Write the section directly — no JSON, no code fences, just the newsletter text."""

NEWSLETTER_USER_TEMPLATE = """Write a newsletter section about this AI news story.

Headline: {headline}
Summary: {summary}
Key takeaway: {key_takeaway}
Source: {source}
Full context: {content}

Write the newsletter section directly. No JSON wrapping."""


def generate_newsletter_draft(
    article_id: int,
    headline: str,
    summary: str,
    key_takeaway: str,
    source_name: str,
    raw_content: str = "",
) -> dict:
    """Generate a newsletter draft for a summarized article.

    Returns dict with: content, draft_id.
    Cost: ~$0.008/draft with claude-sonnet-4-20250514.
    """
    client = _get_client()

    # Use raw content for richer newsletter, truncated
    content_text = raw_content[:4000] if raw_content else summary

    prompt = NEWSLETTER_USER_TEMPLATE.format(
        headline=headline,
        summary=summary,
        key_takeaway=key_takeaway or "",
        source=source_name or "",
        content=content_text,
    )

    try:
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=800,
            system=NEWSLETTER_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        content = response.content[0].text.strip()

        # Save to content_drafts
        with get_db() as db:
            cursor = db.execute(
                """INSERT INTO content_drafts (article_ids, format, generated_content)
                   VALUES (?, 'substack', ?)""",
                (str(article_id), content),
            )
            draft_id = cursor.lastrowid

        return {"content": content, "draft_id": draft_id}

    except anthropic.RateLimitError:
        logger.warning("Rate limited by Claude API, backing off 30s")
        time.sleep(30)
        return generate_newsletter_draft(
            article_id, headline, summary, key_takeaway, source_name, raw_content
        )
    except Exception as e:
        logger.error(f"Newsletter generation failed for article {article_id}: {e}")
        return {"error": str(e)}
