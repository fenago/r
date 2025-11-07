"""
Utility functions for the sourcing news pipeline.
"""
import re
from typing import List, Set
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

def clean_text(text: str) -> str:
    """
    Clean and normalize text for processing.

    Args:
        text: Raw text

    Returns:
        Cleaned text
    """
    # Remove HTML tags
    text = re.sub(r'<[^>]+>', '', text)

    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text)

    # Remove special characters but keep punctuation
    text = re.sub(r'[^\w\s.,!?;:()\-\']', '', text)

    return text.strip()

def extract_keywords(text: str, min_length: int = 3) -> Set[str]:
    """
    Extract meaningful keywords from text.

    Args:
        text: Input text
        min_length: Minimum word length

    Returns:
        Set of lowercase keywords
    """
    # Tokenize
    words = re.findall(r'\w+', text.lower())

    # Filter
    keywords = {
        word for word in words
        if len(word) >= min_length and not word.isdigit()
    }

    return keywords

def is_recent(timestamp: float, days: int = 7) -> bool:
    """
    Check if timestamp is within recent time window.

    Args:
        timestamp: Unix timestamp
        days: Number of days to consider recent

    Returns:
        True if recent, False otherwise
    """
    try:
        article_date = datetime.fromtimestamp(timestamp)
        cutoff_date = datetime.now() - timedelta(days=days)
        return article_date >= cutoff_date
    except Exception:
        return True  # Assume recent if we can't parse

def format_date(timestamp: float, format_str: str = "%Y-%m-%d") -> str:
    """
    Format timestamp as date string.

    Args:
        timestamp: Unix timestamp
        format_str: strftime format string

    Returns:
        Formatted date string
    """
    try:
        return datetime.fromtimestamp(timestamp).strftime(format_str)
    except Exception:
        return "Unknown"

def truncate_text(text: str, max_length: int = 200, suffix: str = "...") -> str:
    """
    Truncate text to max length, trying to break at word boundaries.

    Args:
        text: Text to truncate
        max_length: Maximum length
        suffix: Suffix to add when truncated

    Returns:
        Truncated text
    """
    if len(text) <= max_length:
        return text

    # Try to break at last space before max_length
    truncated = text[:max_length]
    last_space = truncated.rfind(' ')

    if last_space > max_length * 0.8:  # Use space if it's not too far back
        truncated = truncated[:last_space]

    return truncated + suffix

def batch_items(items: List, batch_size: int = 10) -> List[List]:
    """
    Split items into batches.

    Args:
        items: List of items
        batch_size: Size of each batch

    Returns:
        List of batches
    """
    return [items[i:i + batch_size] for i in range(0, len(items), batch_size)]

def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """
    Safely divide two numbers, returning default if denominator is zero.

    Args:
        numerator: Numerator
        denominator: Denominator
        default: Default value if division by zero

    Returns:
        Result or default
    """
    try:
        if denominator == 0:
            return default
        return numerator / denominator
    except Exception:
        return default

def parse_date_flexible(date_str: str) -> datetime:
    """
    Try to parse date string using multiple common formats.

    Args:
        date_str: Date string to parse

    Returns:
        datetime object or None if parsing fails
    """
    formats = [
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%B %d, %Y",
        "%b %d, %Y",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue

    logger.warning(f"Could not parse date: {date_str}")
    return None
