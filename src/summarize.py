"""
Two-stage summarization: local model for map step, OpenAI for reduce/polish.
"""
import os
from typing import List
import logging

logger = logging.getLogger(__name__)

def local_summarize_batch(texts: List[str], model: str = "llama3.1:8b",
                          max_length: int = 4000) -> List[str]:
    """
    Summarize texts using local LLM via Ollama.

    Args:
        texts: List of article texts to summarize
        model: Ollama model name (default: llama3.1:8b)
        max_length: Maximum input text length per article

    Returns:
        List of summaries (2 sentences each)
    """
    try:
        import ollama

        outs = []
        prompt_template = """Summarize this news article in 2 concise sentences for a plastics sourcing manager. Focus on business impact, pricing, supply chain, or regulatory changes.

Article:
{text}

Summary:"""

        logger.info(f"Summarizing {len(texts)} articles with local model {model}")

        for i, text in enumerate(texts):
            try:
                # Truncate text if needed
                truncated_text = text[:max_length]

                prompt = prompt_template.format(text=truncated_text)

                response = ollama.chat(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                    options={"temperature": 0.3}
                )

                summary = response["message"]["content"].strip()
                outs.append(summary)

                if (i + 1) % 5 == 0:
                    logger.info(f"Summarized {i + 1}/{len(texts)} articles")

            except Exception as e:
                logger.warning(f"Error summarizing article {i}: {e}")
                # Fallback: use first 200 chars
                outs.append(text[:200] + "...")

        logger.info(f"Completed local summarization: {len(outs)} summaries generated")
        return outs

    except ImportError:
        logger.warning("Ollama not available. Install with: pip install ollama")
        logger.info("Using fallback: truncated text")
        return [text[:200] + "..." for text in texts]
    except Exception as e:
        logger.error(f"Error in local summarization: {e}")
        return [text[:200] + "..." for text in texts]

def openai_reduce(abstracts: List[str], api_model: str = "gpt-4o-mini",
                  top_n: int = 10) -> str:
    """
    Polish and reduce abstracts to top N using OpenAI API.

    This is the single API call that polishes local summaries into a concise briefing.

    Args:
        abstracts: List of article summaries from local model
        api_model: OpenAI model to use (default: gpt-4o-mini for cost efficiency)
        top_n: Number of top stories to include

    Returns:
        Formatted string with top N stories as bullets
    """
    try:
        import openai

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            logger.error("OPENAI_API_KEY not found in environment")
            return _fallback_reduce(abstracts, top_n)

        client = openai.OpenAI(api_key=api_key)

        system_prompt = """You are an expert category sourcing analyst for plastics and packaging materials.

Your task:
1. Review the article summaries below
2. Select the TOP 10 most relevant and impactful stories for a Global Sourcing Manager focusing on:
   - Plastics/resin pricing and availability (PE, PP, PVC, PET, PS)
   - Feedstock costs (crude oil, naphtha, ethylene, propylene)
   - Ocean freight and logistics (especially USA-China routes)
   - Tariffs, trade policy, and regulatory changes
   - Supplier/manufacturer news
   - Sustainability and recycling trends

3. For each selected story, create a concise bullet point (max 30 words) with format:
   [REGION] — Headline — Brief impact statement

Prioritize stories with clear business impact. Deduplicate similar stories. Be concise and actionable."""

        user_content = "Article Summaries:\n\n" + "\n\n---\n\n".join(
            f"{i+1}. {abstract}" for i, abstract in enumerate(abstracts)
        )

        logger.info(f"Calling OpenAI API ({api_model}) to reduce {len(abstracts)} summaries to top {top_n}")

        response = client.chat.completions.create(
            model=api_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            temperature=0.2,
            max_tokens=1500
        )

        result = response.choices[0].message.content

        logger.info(f"OpenAI reduce completed. Tokens used: {response.usage.total_tokens}")

        return result

    except ImportError:
        logger.warning("OpenAI library not installed. Install with: pip install openai")
        return _fallback_reduce(abstracts, top_n)
    except Exception as e:
        logger.error(f"Error in OpenAI reduce: {e}")
        return _fallback_reduce(abstracts, top_n)

def _fallback_reduce(abstracts: List[str], top_n: int = 10) -> str:
    """
    Fallback method when OpenAI is not available.
    Simply takes first N abstracts and formats as bullets.
    """
    logger.info(f"Using fallback reduce: returning top {top_n} abstracts")

    bullets = []
    for i, abstract in enumerate(abstracts[:top_n], 1):
        # Simple formatting
        bullets.append(f"{i}. {abstract}")

    return "\n".join(bullets)

def create_summary_text(item) -> str:
    """
    Create a full text representation of an item for summarization.

    Args:
        item: Item object with title, summary, link

    Returns:
        Formatted text for summarization
    """
    return f"""Title: {item.title}
Source: {item.source}
URL: {item.link}
Content: {item.summary}"""
