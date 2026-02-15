from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse


def normalize_url(url: str) -> str:
    """Strip tracking params and normalize for dedup comparison."""
    parsed = urlparse(url)
    tracking_params = {
        "utm_source", "utm_medium", "utm_campaign", "utm_content",
        "utm_term", "ref", "source", "fbclid", "gclid",
    }
    qs = parse_qs(parsed.query)
    cleaned_qs = {k: v for k, v in qs.items() if k not in tracking_params}
    cleaned = parsed._replace(
        query=urlencode(cleaned_qs, doseq=True),
        fragment="",
    )
    return urlunparse(cleaned).rstrip("/")


def content_fingerprint(title: str, content: str = "") -> str:
    """Generate a fingerprint for near-duplicate detection."""
    text = f"{title} {content[:200]}".lower()
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def is_likely_duplicate(
    title: str,
    existing_titles: list[str],
    threshold: float = 0.85,
) -> bool:
    """Simple word-overlap check for near-duplicate titles."""
    title_words = set(title.lower().split())
    if not title_words:
        return False

    for existing in existing_titles:
        existing_words = set(existing.lower().split())
        if not existing_words:
            continue
        union_size = len(title_words | existing_words)
        if union_size == 0:
            continue
        overlap = len(title_words & existing_words) / union_size
        # Jaccard similarity
        if overlap >= threshold:
            return True
    return False
