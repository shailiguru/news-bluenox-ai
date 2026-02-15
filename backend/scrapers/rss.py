from __future__ import annotations

import hashlib
import logging
from datetime import datetime

import feedparser

from backend.scrapers.base import BaseNewsScraper, RawArticle, strip_html

logger = logging.getLogger(__name__)


class RSSFeedScraper(BaseNewsScraper):
    source_type = "rss"
    delay_seconds = 1.5

    def fetch_articles(self, source: dict) -> list[RawArticle]:
        rss_url = source.get("rss_url")
        if not rss_url:
            return []

        self._delay()
        resp = self.client.get(rss_url)
        resp.raise_for_status()

        feed = feedparser.parse(resp.text)
        max_articles = int(source.get("max_articles", 25))
        results: list[RawArticle] = []

        for entry in feed.entries[:max_articles]:
            link = entry.get("link", "")
            guid = entry.get("id", link)
            if not link:
                continue

            external_id = hashlib.sha256(guid.encode()).hexdigest()[:16]

            # Extract content from RSS entry
            content = ""
            if hasattr(entry, "content") and entry.content:
                content = entry.content[0].get("value", "")
            elif hasattr(entry, "summary"):
                content = entry.get("summary", "")
            content = strip_html(content)

            # Parse published date
            published = ""
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                try:
                    published = datetime(*entry.published_parsed[:6]).isoformat()
                except Exception:
                    published = entry.get("published", "")
            elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
                try:
                    published = datetime(*entry.updated_parsed[:6]).isoformat()
                except Exception:
                    published = entry.get("updated", "")

            results.append(RawArticle(
                external_id=f"rss_{source['slug']}_{external_id}",
                title=entry.get("title", "").strip(),
                url=link,
                author=entry.get("author", ""),
                published_at=published,
                content=content,
                source_slug=source["slug"],
            ))

        logger.info(f"RSS [{source['slug']}]: fetched {len(results)} articles")
        return results
