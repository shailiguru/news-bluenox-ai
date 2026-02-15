from __future__ import annotations

import logging
import re
import sqlite3
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import httpx

logger = logging.getLogger(__name__)


@dataclass
class RawArticle:
    external_id: str
    title: str
    url: str
    author: str = ""
    published_at: str = ""
    content: str = ""
    source_slug: str = ""


@dataclass
class ScrapeReport:
    source_name: str
    source_slug: str
    new_articles: int = 0
    skipped_duplicates: int = 0
    errors: list[str] = field(default_factory=list)


def strip_html(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


class BaseNewsScraper(ABC):
    source_type: str = "unknown"
    delay_seconds: float = 2.0

    def __init__(self):
        self.client = httpx.Client(
            timeout=30.0,
            headers={
                "User-Agent": "BluenoxAI-NewsBot/1.0 (contact: guru@bluenox.ai)"
            },
            follow_redirects=True,
        )

    def close(self):
        self.client.close()

    def _delay(self):
        time.sleep(self.delay_seconds)

    @abstractmethod
    def fetch_articles(self, source: dict) -> list[RawArticle]:
        ...

    def scrape_source(
        self,
        source_id: int,
        source: dict,
        db: sqlite3.Connection,
    ) -> ScrapeReport:
        report = ScrapeReport(
            source_name=source["name"],
            source_slug=source["slug"],
        )
        try:
            raw_articles = self.fetch_articles(source)
        except httpx.HTTPStatusError as e:
            msg = f"{source['name']}: HTTP {e.response.status_code}"
            logger.error(msg)
            report.errors.append(msg)
            return report
        except Exception as e:
            msg = f"{source['name']}: {type(e).__name__}: {e}"
            logger.error(msg)
            report.errors.append(msg)
            return report

        for article in raw_articles:
            try:
                db.execute(
                    """INSERT INTO articles
                       (external_id, source_id, title, url, author,
                        published_at, raw_content)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        article.external_id,
                        source_id,
                        article.title,
                        article.url,
                        article.author,
                        article.published_at,
                        article.content,
                    ),
                )
                report.new_articles += 1
            except sqlite3.IntegrityError:
                report.skipped_duplicates += 1

        return report
