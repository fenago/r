"""
Hybrid deduplication using exact matching and embedding-based near-duplicate detection.
"""
from collections import defaultdict
from typing import List, Callable, Tuple
import numpy as np
import logging

logger = logging.getLogger(__name__)

def exact_key(item) -> Tuple[str, str]:
    """Generate exact deduplication key from title and source."""
    return (item.title.lower().strip(), item.source)

def dedupe(items: List, embed_fn: Callable, sim_thresh: float = 0.82) -> List:
    """
    Two-stage deduplication: exact matching followed by embedding similarity.

    Stage 1: Remove exact duplicates by (title, source) key
    Stage 2: Cluster near-duplicates using cosine similarity on embeddings

    Args:
        items: List of Item objects to deduplicate
        embed_fn: Function that takes list of texts and returns normalized embeddings
        sim_thresh: Cosine similarity threshold for near-duplicate detection (0-1)

    Returns:
        List of representative items (one per cluster)
    """
    if not items:
        return []

    # Stage 1: Exact deduplication
    seen = set()
    uniq = []
    for it in items:
        k = exact_key(it)
        if k in seen:
            continue
        seen.add(k)
        uniq.append(it)

    logger.info(f"Stage 1 (exact): {len(items)} -> {len(uniq)} items")

    if len(uniq) <= 1:
        return uniq

    # Stage 2: Near-duplicate detection with embeddings
    try:
        texts = [f"{x.title}. {x.summary[:500]}" for x in uniq]
        vecs = embed_fn(texts)  # (N, d) normalized vectors

        if not isinstance(vecs, np.ndarray):
            vecs = np.array(vecs)

        # Ensure normalized
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1  # Avoid division by zero
        vecs = vecs / norms

        # Greedy clustering by similarity
        keep = []  # Indices of cluster representatives
        clusters = defaultdict(list)  # Maps rep index -> member indices

        for i, v in enumerate(vecs):
            assigned = False
            for j in keep:
                # Compute cosine similarity
                sim = float(vecs[j] @ v)
                if sim >= sim_thresh:
                    clusters[j].append(i)
                    assigned = True
                    break

            if not assigned:
                keep.append(i)
                clusters[i] = [i]

        reps = [uniq[j] for j in keep]

        logger.info(f"Stage 2 (embedding): {len(uniq)} -> {len(reps)} items "
                   f"({len(uniq) - len(reps)} near-duplicates removed)")

        # Log largest clusters for debugging
        cluster_sizes = sorted([(len(v), k) for k, v in clusters.items()], reverse=True)
        if cluster_sizes:
            top_clusters = cluster_sizes[:3]
            logger.debug(f"Largest clusters: {[(size, uniq[idx].title[:50]) for size, idx in top_clusters]}")

        return reps

    except Exception as e:
        logger.error(f"Error in embedding-based deduplication: {e}")
        logger.info("Falling back to exact deduplication only")
        return uniq

def simhash(text: str, hash_bits: int = 64) -> int:
    """
    Simple SimHash implementation for fast near-duplicate detection.
    Alternative to embedding-based approach for very large datasets.

    Args:
        text: Input text to hash
        hash_bits: Number of bits in hash (default 64)

    Returns:
        Integer hash value
    """
    import hashlib

    # Tokenize and create feature hashes
    tokens = text.lower().split()
    v = [0] * hash_bits

    for token in tokens:
        h = int(hashlib.md5(token.encode()).hexdigest(), 16)
        for i in range(hash_bits):
            if h & (1 << i):
                v[i] += 1
            else:
                v[i] -= 1

    # Generate final hash
    fingerprint = 0
    for i in range(hash_bits):
        if v[i] > 0:
            fingerprint |= (1 << i)

    return fingerprint

def hamming_distance(hash1: int, hash2: int) -> int:
    """Count number of differing bits between two hashes."""
    return bin(hash1 ^ hash2).count('1')
