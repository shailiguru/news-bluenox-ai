from __future__ import annotations

import json
import logging
import time
from typing import Optional

import anthropic

from backend.config import settings

logger = logging.getLogger(__name__)

_client: Optional[anthropic.Anthropic] = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        if not settings.anthropic_api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not configured")
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    return _client


SUMMARIZE_SYSTEM_PROMPT = """You are an AI news analyst writing for an audience of AI Product Managers.

For each article, provide:
1. A rewritten headline optimized for AI PMs (max 100 chars)
2. A 2-3 sentence summary focusing on: what happened and why it matters for someone building or managing AI products
3. A single-sentence key takeaway — the actionable "so what"
4. Category tags from this list: Model Release, Product Launch, Funding/M&A, Policy/Regulation, Research Breakthrough, Industry Trend, AI in Healthcare, AI in EdTech, Hiring/Org Changes, Responsible AI, Developer Tools, Infrastructure
5. Impact level: Low (nice to know), Medium (worth tracking), High (affects strategy), Breaking (drop everything and read this)

Always filter through the lens of: "How does this affect someone building AI products?"
Skip pure hype. Focus on practical implications.

Respond with valid JSON only. No markdown, no code fences."""

SUMMARIZE_USER_TEMPLATE = """Analyze this article for an AI Product Manager audience.

Title: {title}
Source: {source}
Content:
{content}

Respond with this exact JSON structure:
{{
  "headline": "AI PM-optimized headline (max 100 chars)",
  "summary": "2-3 sentence summary with AI PM implications",
  "key_takeaway": "Single sentence actionable takeaway",
  "categories": ["Category1", "Category2"],
  "impact_level": "Low|Medium|High|Breaking"
}}"""


def summarize_article(
    title: str,
    content: str,
    source_name: str,
    max_content_chars: int = 4000,
) -> dict:
    """Call Claude API to summarize a single article.

    Returns dict with: headline, summary, key_takeaway, categories, impact_level.
    Cost: ~$0.006/article with claude-sonnet-4-20250514.
    """
    client = _get_client()

    truncated = content[:max_content_chars] if content else title

    prompt = SUMMARIZE_USER_TEMPLATE.format(
        title=title,
        source=source_name,
        content=truncated,
    )

    try:
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=settings.max_summary_tokens,
            system=SUMMARIZE_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text

        # Try to parse JSON, handling potential markdown fences
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()

        result = json.loads(cleaned)
        return {
            "headline": result.get("headline", title)[:100],
            "summary": result.get("summary", ""),
            "key_takeaway": result.get("key_takeaway", ""),
            "categories": result.get("categories", []),
            "impact_level": result.get("impact_level", "Medium"),
        }
    except json.JSONDecodeError:
        logger.error(f"Failed to parse Claude response as JSON for: {title}")
        return {
            "headline": title[:100],
            "summary": "",
            "key_takeaway": "",
            "categories": [],
            "impact_level": "Medium",
        }
    except anthropic.RateLimitError:
        logger.warning("Rate limited by Claude API, backing off 30s")
        time.sleep(30)
        return summarize_article(title, content, source_name, max_content_chars)
    except Exception as e:
        logger.error(f"Summarization failed for '{title}': {e}")
        return {
            "headline": title[:100],
            "summary": "",
            "key_takeaway": "",
            "categories": [],
            "impact_level": "Medium",
        }


def summarize_batch(articles: list[dict], delay: float = 1.0) -> list[dict]:
    """Summarize multiple articles with rate limiting."""
    results = []
    for article in articles:
        result = summarize_article(
            title=article["title"],
            content=article.get("raw_content", ""),
            source_name=article.get("source_name", ""),
        )
        results.append(result)
        time.sleep(delay)
    return results
