#!/usr/bin/env python3
"""
Main orchestrator for the sourcing news pipeline.

Usage:
    python src/main.py [--config config/feeds.yaml] [--debug]
"""
import yaml
import os
import sys
import argparse
import logging
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from ingest_feeds import fetch_rss, filter_by_keywords
from dedupe import dedupe
from rank import rank
from summarize import local_summarize_batch, openai_reduce, create_summary_text
from email_render import render_email, render_text_version
from models_local import get_embedder, get_profile_vec, check_ollama_available, check_openai_available
from markets import fetch_all_markets, format_market_table

def setup_logging(debug: bool = False):
    """Configure logging for the pipeline."""
    level = logging.DEBUG if debug else logging.INFO

    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Reduce noise from external libraries
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('sentence_transformers').setLevel(logging.WARNING)

def load_config(config_path: str) -> dict:
    """Load YAML configuration file."""
    logger = logging.getLogger(__name__)

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        logger.info(f"Loaded config from {config_path}")
        return config
    except Exception as e:
        logger.error(f"Error loading config: {e}")
        sys.exit(1)

def run_pipeline(config_path: str = "config/feeds.yaml",
                top_n: int = 20,
                use_local_summary: bool = True,
                use_openai_reduce: bool = True):
    """
    Run the full news aggregation pipeline.

    Args:
        config_path: Path to feeds config YAML
        top_n: Number of articles to summarize
        use_local_summary: Use local LLM for initial summaries
        use_openai_reduce: Use OpenAI for final polishing

    Returns:
        Path to generated newsletter HTML
    """
    logger = logging.getLogger(__name__)

    logger.info("=" * 80)
    logger.info("SOURCING NEWS PIPELINE - START")
    logger.info("=" * 80)

    # Load configuration
    cfg = load_config(config_path)

    # Step 1: Ingest RSS feeds
    logger.info("\n[STEP 1/7] Ingesting RSS feeds...")
    items = fetch_rss(cfg.get("rss", []))

    if not items:
        logger.error("No items fetched from RSS feeds. Exiting.")
        sys.exit(1)

    # Filter by deny terms
    items = filter_by_keywords(items, cfg.get("allow_terms", []), cfg.get("deny_terms", []))

    # Step 2: Load embedding model
    logger.info("\n[STEP 2/7] Loading embedding model...")
    embed_fn = get_embedder("sentence-transformers/bge-small-en-v1.5")
    profile_vec = get_profile_vec(embed_fn)

    # Step 3: Deduplicate
    logger.info("\n[STEP 3/7] Deduplicating articles...")
    unique_items = dedupe(items, embed_fn, sim_thresh=0.82)

    # Step 4: Rank by relevance
    logger.info("\n[STEP 4/7] Ranking by relevance...")
    ranked_items, scores = rank(
        unique_items,
        embed_fn,
        profile_vec,
        cfg.get("allow_terms", []),
        top_n=None  # Keep all for now
    )

    # Take top N for summarization
    top_items = ranked_items[:top_n]

    logger.info(f"Selected top {len(top_items)} articles for summarization")

    # Step 5: Summarize
    logger.info("\n[STEP 5/7] Generating summaries...")

    # Create full text for each item
    full_texts = [create_summary_text(item) for item in top_items]

    if use_local_summary and check_ollama_available():
        abstracts = local_summarize_batch(full_texts, model="llama3.1:8b")
    else:
        logger.warning("Local summarization not available, using truncated text")
        abstracts = [text[:300] + "..." for text in full_texts]

    # Polish with OpenAI
    if use_openai_reduce and check_openai_available():
        final_bullets = openai_reduce(abstracts, api_model="gpt-4o-mini", top_n=10)
    else:
        logger.warning("OpenAI reduce not available, using fallback")
        final_bullets = "\n".join(f"{i+1}. {abstract}" for i, abstract in enumerate(abstracts[:10]))

    # Step 6: Fetch market data
    logger.info("\n[STEP 6/7] Fetching market data...")

    markets_data = fetch_all_markets(
        eia_api_key=os.environ.get("EIA_API_KEY"),
        fred_api_key=os.environ.get("FRED_API_KEY")
    )

    markets_rows = format_market_table(markets_data)

    # Step 7: Render email
    logger.info("\n[STEP 7/7] Rendering newsletter...")

    html_path = render_email(final_bullets, markets_rows, out_path="out/newsletter.html")
    txt_path = render_text_version(final_bullets, markets_rows, out_path="out/newsletter.txt")

    logger.info("=" * 80)
    logger.info("PIPELINE COMPLETE")
    logger.info("=" * 80)
    logger.info(f"HTML Newsletter: {html_path}")
    logger.info(f"Text Newsletter: {txt_path}")
    logger.info(f"Processed {len(items)} items -> {len(unique_items)} unique -> Top {len(top_items)} summarized")

    return html_path

def main():
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description="Sourcing News Aggregation Pipeline")

    parser.add_argument(
        "--config",
        default="config/feeds.yaml",
        help="Path to feeds configuration YAML (default: config/feeds.yaml)"
    )

    parser.add_argument(
        "--top-n",
        type=int,
        default=20,
        help="Number of top articles to summarize (default: 20)"
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )

    parser.add_argument(
        "--no-local-summary",
        action="store_true",
        help="Disable local LLM summarization (use truncation)"
    )

    parser.add_argument(
        "--no-openai",
        action="store_true",
        help="Disable OpenAI API calls (use fallback)"
    )

    args = parser.parse_args()

    # Setup logging
    setup_logging(debug=args.debug)

    # Run pipeline
    try:
        run_pipeline(
            config_path=args.config,
            top_n=args.top_n,
            use_local_summary=not args.no_local_summary,
            use_openai_reduce=not args.no_openai
        )
    except KeyboardInterrupt:
        logging.info("\nPipeline interrupted by user")
        sys.exit(1)
    except Exception as e:
        logging.error(f"Pipeline failed: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
