import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from backend.config import settings

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    url TEXT NOT NULL,
    rss_url TEXT,
    tier INTEGER NOT NULL DEFAULT 2,
    scrape_method TEXT NOT NULL DEFAULT 'rss',
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    external_id TEXT,
    source_id INTEGER REFERENCES sources(id),
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    author TEXT,
    published_at TEXT,
    scraped_at TEXT DEFAULT (datetime('now')),
    raw_content TEXT,
    ai_headline TEXT,
    summary TEXT,
    ai_key_takeaway TEXT,
    impact_level TEXT,
    summary_bullet_points TEXT,
    topics TEXT,
    is_breaking INTEGER DEFAULT 0,
    relevance_score REAL,
    is_active INTEGER DEFAULT 1,
    UNIQUE(external_id, source_id)
);

CREATE TABLE IF NOT EXISTS article_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER UNIQUE REFERENCES articles(id),
    total_score REAL,
    ai_pm_relevance REAL,
    recency REAL,
    source_authority REAL,
    cross_source_coverage REAL,
    domain_relevance REAL,
    novelty REAL,
    scored_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS scrape_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_type TEXT,
    started_at TEXT DEFAULT (datetime('now')),
    completed_at TEXT,
    articles_found INTEGER DEFAULT 0,
    articles_new INTEGER DEFAULT 0,
    articles_summarized INTEGER DEFAULT 0,
    errors TEXT,
    duration_seconds REAL
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER REFERENCES articles(id),
    alert_type TEXT NOT NULL,
    email_subject TEXT NOT NULL,
    email_body TEXT NOT NULL,
    sent_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS content_drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_ids TEXT NOT NULL,
    format TEXT NOT NULL CHECK(format IN ('linkedin', 'substack', 'x_thread')),
    generated_content TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT DEFAULT (datetime('now'))
);
"""

_DEFAULT_SETTINGS = {
    "alert_email": "",
    "alert_max_per_day": "3",
    "alerts_sent_today": "0",
    "alerts_reset_date": "",
    "premium_password_hash": "",
    "breaking_news_threshold": "3",
    "max_articles_per_source": "25",
    "summary_model": "claude-sonnet-4-20250514",
    "relevance_score_weights": json.dumps({
        "ai_pm_relevance": 0.25,
        "recency": 0.20,
        "source_authority": 0.15,
        "cross_source_coverage": 0.15,
        "domain_relevance": 0.15,
        "novelty": 0.10,
    }),
    "last_scrape_time": "",
    "last_scrape_new_articles": "0",
    "last_scrape_errors": "",
}


def get_db_path() -> str:
    return settings.database_path


def _ensure_dir(path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def get_db():
    path = get_db_path()
    _ensure_dir(path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as db:
        db.executescript(_SCHEMA)
        _seed_settings(db)
        _seed_sources(db)


def _seed_settings(db: sqlite3.Connection) -> None:
    for key, value in _DEFAULT_SETTINGS.items():
        db.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
            (key, value),
        )


def _seed_sources(db: sqlite3.Connection) -> None:
    existing = db.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
    if existing > 0:
        return

    data_path = Path(__file__).parent / "data" / "sources.json"
    if not data_path.exists():
        return

    with open(data_path) as f:
        sources = json.load(f)

    for s in sources:
        db.execute(
            """INSERT INTO sources (name, slug, url, rss_url, tier, scrape_method)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (s["name"], s["slug"], s["url"], s.get("rss_url"), s["tier"], s["scrape_method"]),
        )
