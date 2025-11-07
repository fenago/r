"""
RSS feed ingestion with URL normalization and basic deduplication.
"""
from dataclasses import dataclass
import feedparser
import re
import hashlib
import time
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode
from typing import List
import logging

logger = logging.getLogger(__name__)

@dataclass
class Item:
    """Represents a single news item from an RSS feed."""
    id: str
    title: str
    link: str
    published: float
    summary: str
    source: str

def _canonical_url(url: str) -> str:
    """
    Normalize URL by removing tracking parameters and ensuring consistent format.

    Args:
        url: Raw URL from feed

    Returns:
        Canonicalized URL without UTM/tracking params
    """
    try:
        p = urlparse(url)
        # Remove common tracking parameters
        qs = [(k, v) for k, v in parse_qsl(p.query)
              if not k.lower().startswith(("utm_", "fbclid", "mc_", "icid"))]
        return urlunparse((p.scheme, p.netloc, p.path, p.params,
                          urlencode(qs, doseq=True), ""))
    except Exception as e:
        logger.warning(f"Error canonicalizing URL {url}: {e}")
        return url

def fetch_rss(feed_urls: List[str], timeout: int = 30) -> List[Item]:
    """
    Fetch and parse multiple RSS feeds into normalized Item objects.

    Args:
        feed_urls: List of RSS feed URLs to fetch
        timeout: Timeout in seconds for each feed request

    Returns:
        List of Item objects from all feeds
    """
    out = []
    for feed_url in feed_urls:
        try:
            logger.info(f"Fetching feed: {feed_url}")
            d = feedparser.parse(feed_url, timeout=timeout)

            if d.bozo and hasattr(d, 'bozo_exception'):
                logger.warning(f"Feed parse warning for {feed_url}: {d.bozo_exception}")

            for e in d.entries:
                try:
                    link = _canonical_url(e.get("link", ""))
                    if not link:
                        continue

                    # Clean title
                    title = re.sub(r"\s+", " ", e.get("title", "")).strip()
                    if not title:
                        continue

                    # Get summary/description
                    summ = e.get("summary", "") or e.get("description", "")
                    summ = re.sub(r"\s+", " ", summ)[:2000]  # Limit summary length

                    # Parse publication time
                    pub = e.get("published_parsed") or e.get("updated_parsed")
                    ts = time.mktime(pub) if pub else time.time()

                    # Extract source domain
                    src = urlparse(link).netloc

                    # Generate unique ID
                    doc_id = hashlib.md5((title + link).encode()).hexdigest()

                    out.append(Item(doc_id, title, link, ts, summ, src))

                except Exception as e:
                    logger.warning(f"Error parsing entry from {feed_url}: {e}")
                    continue

            logger.info(f"Fetched {len(d.entries)} items from {feed_url}")

        except Exception as e:
            logger.error(f"Error fetching feed {feed_url}: {e}")
            continue

    logger.info(f"Total items fetched: {len(out)}")
    return out

def filter_by_keywords(items: List[Item], allow_terms: List[str],
                       deny_terms: List[str]) -> List[Item]:
    """
    Filter items based on allow/deny keyword lists.

    Args:
        items: List of items to filter
        allow_terms: Keywords that boost relevance (soft filter)
        deny_terms: Keywords that exclude items (hard filter)

    Returns:
        Filtered list of items
    """
    filtered = []
    for item in items:
        text = (item.title + " " + item.summary).lower()

        # Hard filter: exclude if contains deny terms
        if any(term.lower() in text for term in deny_terms):
            continue

        filtered.append(item)

    logger.info(f"Filtered {len(items)} -> {len(filtered)} items (removed {len(items) - len(filtered)})")
    return filtered
