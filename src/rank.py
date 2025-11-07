"""
Relevance ranking using hybrid approach: BM25 + embedding similarity + keyword boost.
"""
from rank_bm25 import BM25Okapi
import numpy as np
import re
from typing import List, Tuple, Callable
import logging

logger = logging.getLogger(__name__)

# Task profile for plastics sourcing team
TASK_PROFILE = """
Global Sourcing Team for plastics, containers, trays, and packaging materials.
Focus: Resin pricing (PE, PP, PVC, PET, PS), monomer feedstocks (ethylene, propylene, naphtha),
freight costs (ocean, FBX, WCI), USA-China trade, tariffs, supplier relationships,
port congestion, manufacturing trends, sustainability, recycling, and regulatory changes.
"""

def rank(items: List, embed_fn: Callable, profile_vec: np.ndarray,
         keyword_boost: List[str], top_n: int = None) -> Tuple[List, np.ndarray]:
    """
    Rank items by relevance using hybrid scoring approach.

    Score = 0.4 * BM25 + 0.4 * Embedding Similarity + 0.2 * Keyword Boost

    Args:
        items: List of Item objects to rank
        embed_fn: Function to generate embeddings
        profile_vec: Pre-computed embedding vector for task profile
        keyword_boost: List of important keywords
        top_n: Optional limit on number of results

    Returns:
        Tuple of (ranked items, scores)
    """
    if not items:
        return [], np.array([])

    try:
        # Prepare corpus for BM25
        corpus = []
        for x in items:
            text = f"{x.title} {x.summary}".lower()
            tokens = re.findall(r'\w+', text)
            corpus.append(tokens)

        # BM25 scoring
        bm25 = BM25Okapi(corpus)
        query_tokens = re.findall(r'\w+', TASK_PROFILE.lower())
        bm_scores = bm25.get_scores(query_tokens)

        # Normalize BM25 scores
        if bm_scores.max() > 0:
            bm_scores = bm_scores / bm_scores.max()

        logger.debug(f"BM25 scores - min: {bm_scores.min():.3f}, max: {bm_scores.max():.3f}, mean: {bm_scores.mean():.3f}")

        # Embedding similarity
        texts = [f"{x.title}. {x.summary[:500]}" for x in items]
        vecs = embed_fn(texts)

        if not isinstance(vecs, np.ndarray):
            vecs = np.array(vecs)

        # Ensure normalized
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1
        vecs = vecs / norms

        # Compute cosine similarity with profile
        cos_scores = vecs @ profile_vec

        logger.debug(f"Embedding scores - min: {cos_scores.min():.3f}, max: {cos_scores.max():.3f}, mean: {cos_scores.mean():.3f}")

        # Keyword boost
        kw_scores = np.array([
            sum(2.0 for k in keyword_boost if k.lower() in (x.title + x.summary).lower())
            for x in items
        ])

        # Normalize keyword scores
        if kw_scores.max() > 0:
            kw_scores = kw_scores / kw_scores.max()

        logger.debug(f"Keyword scores - min: {kw_scores.min():.3f}, max: {kw_scores.max():.3f}, mean: {kw_scores.mean():.3f}")

        # Combined score with weights
        scores = 0.4 * bm_scores + 0.4 * cos_scores + 0.2 * kw_scores

        # Sort by score descending
        order = np.argsort(-scores)

        if top_n:
            order = order[:top_n]

        ranked_items = [items[i] for i in order]
        ranked_scores = scores[order]

        logger.info(f"Ranked {len(items)} items. Top score: {ranked_scores[0]:.3f}, Bottom: {ranked_scores[-1]:.3f}")

        # Log top items for debugging
        for i in range(min(5, len(ranked_items))):
            logger.debug(f"Rank {i+1} (score {ranked_scores[i]:.3f}): {ranked_items[i].title[:60]}")

        return ranked_items, ranked_scores

    except Exception as e:
        logger.error(f"Error in ranking: {e}")
        logger.info("Returning items in original order")
        return items[:top_n] if top_n else items, np.zeros(len(items))

def explain_score(item, embed_fn, profile_vec, keyword_boost) -> dict:
    """
    Generate detailed scoring breakdown for a single item (useful for debugging).

    Args:
        item: Item to explain
        embed_fn: Embedding function
        profile_vec: Profile embedding
        keyword_boost: Keyword list

    Returns:
        Dictionary with score components
    """
    # BM25
    text = f"{item.title} {item.summary}".lower()
    tokens = re.findall(r'\w+', text)
    bm25 = BM25Okapi([tokens, re.findall(r'\w+', TASK_PROFILE.lower())])
    bm_score = bm25.get_scores(re.findall(r'\w+', TASK_PROFILE.lower()))[0]

    # Embedding
    vec = embed_fn([f"{item.title}. {item.summary[:500]}"])[0]
    cos_score = float(vec @ profile_vec)

    # Keywords
    matched_keywords = [k for k in keyword_boost if k.lower() in text]
    kw_score = len(matched_keywords) * 2.0

    return {
        "bm25": bm_score,
        "embedding": cos_score,
        "keywords": kw_score,
        "matched_keywords": matched_keywords,
        "total": 0.4 * bm_score + 0.4 * cos_score + 0.2 * (kw_score / max(1, len(keyword_boost)))
    }
