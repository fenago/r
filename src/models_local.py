"""
Local model helpers for embeddings and text processing.
Uses sentence-transformers for efficient local embeddings.
"""
import numpy as np
from typing import List, Callable
import logging

logger = logging.getLogger(__name__)

# Global model cache
_embedder = None
_profile_vec = None

def get_embedder(model_name: str = "sentence-transformers/bge-small-en-v1.5") -> Callable:
    """
    Get or create a singleton embedding function using sentence-transformers.

    Args:
        model_name: HuggingFace model identifier
                   Default: bge-small-en-v1.5 (384-dim, fast, good quality)

    Returns:
        Function that takes list of texts and returns normalized embeddings
    """
    global _embedder

    if _embedder is None:
        try:
            from sentence_transformers import SentenceTransformer

            logger.info(f"Loading embedding model: {model_name}")
            model = SentenceTransformer(model_name)
            _embedder = model

            logger.info(f"Model loaded. Embedding dimension: {model.get_sentence_embedding_dimension()}")

        except ImportError:
            logger.error("sentence-transformers not installed. Install with: pip install sentence-transformers")
            raise
        except Exception as e:
            logger.error(f"Error loading embedding model: {e}")
            raise

    def embed_fn(texts: List[str]) -> np.ndarray:
        """
        Generate normalized embeddings for a list of texts.

        Args:
            texts: List of strings to embed

        Returns:
            Numpy array of shape (len(texts), embedding_dim), normalized
        """
        try:
            embeddings = _embedder.encode(
                texts,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False
            )

            return embeddings.astype(np.float32)

        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            # Return zero vectors as fallback
            dim = _embedder.get_sentence_embedding_dimension()
            return np.zeros((len(texts), dim), dtype=np.float32)

    return embed_fn

def get_profile_vec(embed_fn: Callable) -> np.ndarray:
    """
    Generate and cache the task profile embedding vector.

    This vector represents the ideal content for the sourcing team and is used
    for similarity-based ranking.

    Args:
        embed_fn: Embedding function from get_embedder()

    Returns:
        Normalized embedding vector for the task profile
    """
    global _profile_vec

    if _profile_vec is None:
        profile_text = """
        Global sourcing team for plastics, packaging, containers, and trays.
        Focus areas: resin pricing and availability (polyethylene, polypropylene, PVC, PET, polystyrene),
        monomer feedstocks (ethylene, propylene, naphtha, crude oil),
        ocean freight costs (Freightos Baltic Index, World Container Index),
        USA-China trade and tariffs, supplier relationships, vendor news,
        port congestion and logistics, manufacturing trends, sustainability,
        recycling technologies, and regulatory changes affecting plastics industry.
        """

        logger.info("Generating task profile embedding")
        _profile_vec = embed_fn([profile_text])[0]

    return _profile_vec

def check_ollama_available() -> bool:
    """
    Check if Ollama is installed and running.

    Returns:
        True if Ollama is available, False otherwise
    """
    try:
        import ollama
        # Try to list models as a health check
        ollama.list()
        logger.info("Ollama is available")
        return True
    except ImportError:
        logger.warning("Ollama package not installed")
        return False
    except Exception as e:
        logger.warning(f"Ollama not available: {e}")
        return False

def check_openai_available() -> bool:
    """
    Check if OpenAI API is configured.

    Returns:
        True if OPENAI_API_KEY is set, False otherwise
    """
    import os

    if os.environ.get("OPENAI_API_KEY"):
        logger.info("OpenAI API key found")
        return True
    else:
        logger.warning("OPENAI_API_KEY not found in environment")
        return False

def download_model_if_needed(model_name: str = "sentence-transformers/bge-small-en-v1.5"):
    """
    Pre-download embedding model to avoid delays during first run.

    Args:
        model_name: Model to download
    """
    try:
        from sentence_transformers import SentenceTransformer

        logger.info(f"Checking/downloading model: {model_name}")
        model = SentenceTransformer(model_name)
        logger.info(f"Model ready: {model_name} (dim={model.get_sentence_embedding_dimension()})")

    except Exception as e:
        logger.error(f"Error downloading model: {e}")
