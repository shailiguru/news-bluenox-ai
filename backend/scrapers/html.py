from __future__ import annotations

import hashlib
import logging

from bs4 import BeautifulSoup

from backend.scrapers.base import BaseNewsScraper, RawArticle

logger = logging.getLogger(__name__)

# Source-specific CSS selectors for article listing pages
SOURCE_SELECTORS = {
    "openai-blog": {
        "article_container": "[class*='blog'] a[href], a[href*='/index/'], a[href*='/research/']",
        "title": "h3, h2, span",
        "base_url": "https://openai.com",
        "link_prefix": "/index/",
    },
    "anthropic-news": {
        "article_container": "a[href*='/research/'], a[href*='/news/']",
        "title": "h3, h2, span",
        "base_url": "https://www.anthropic.com",
        "link_prefix": "/news/",
    },
    "meta-ai-blog": {
        "article_container": "a[href*='/blog/']",
        "title": "h3, h2, span",
        "base_url": "https://ai.meta.com",
        "link_prefix": "/blog/",
    },
    "the-batch": {
        "article_container": "a[href*='/the-batch/']",
        "title": "h3, h2, span",
        "base_url": "https://www.deeplearning.ai",
        "link_prefix": "/the-batch/",
    },
    "reuters-ai": {
        "article_container": "a[href*='/technology/artificial-intelligence/']",
        "title": "h3, span, div",
        "base_url": "https://www.reuters.com",
        "link_prefix": "/technology/artificial-intelligence/",
    },
}

DEFAULT_SELECTORS = {
    "article_container": "article a, .post a, .blog-post a, main a",
    "title": "h2, h3, h4, span",
    "base_url": "",
    "link_prefix": "",
}


class HTMLArticleScraper(BaseNewsScraper):
    source_type = "html"
    delay_seconds = 3.0

    def fetch_articles(self, source: dict) -> list[RawArticle]:
        url = source["url"]
        slug = source["slug"]
        selectors = SOURCE_SELECTORS.get(slug, DEFAULT_SELECTORS)

        self._delay()
        resp = self.client.get(url)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        links = soup.select(selectors["article_container"])

        max_articles = int(source.get("max_articles", 25))
        results: list[RawArticle] = []
        seen_urls: set[str] = set()

        for link_el in links:
            if len(results) >= max_articles:
                break

            href = link_el.get("href", "")
            if not href:
                continue

            # Filter to relevant links using link_prefix
            link_prefix = selectors.get("link_prefix", "")
            if link_prefix and link_prefix not in href:
                continue

            # Resolve relative URLs
            if href.startswith("/"):
                href = selectors["base_url"] + href

            if href in seen_urls:
                continue
            seen_urls.add(href)

            # Extract title
            title = ""
            for selector in selectors["title"].split(", "):
                title_el = link_el.select_one(selector)
                if title_el:
                    title = title_el.get_text(strip=True)
                    break
            if not title:
                title = link_el.get_text(strip=True)
            if not title or len(title) < 10:
                continue

            external_id = hashlib.sha256(href.encode()).hexdigest()[:16]

            results.append(RawArticle(
                external_id=f"html_{slug}_{external_id}",
                title=title,
                url=href,
                source_slug=slug,
            ))

        logger.info(f"HTML [{slug}]: fetched {len(results)} articles")
        return results

    def fetch_article_content(self, url: str) -> str:
        """Fetch full article text for summarization."""
        self._delay()
        try:
            resp = self.client.get(url)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            # Remove non-content elements
            for tag in soup.select("nav, footer, aside, .sidebar, .comments, script, style, header"):
                tag.decompose()

            # Try article tag first, then main, then body
            article = soup.find("article") or soup.find("main") or soup.find("body")
            if article:
                return article.get_text(separator="\n", strip=True)[:5000]
            return ""
        except Exception as e:
            logger.error(f"Content fetch failed for {url}: {e}")
            return ""
