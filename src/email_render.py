"""
Render newsletter as HTML email using Jinja2 templates.
"""
from jinja2 import Environment, FileSystemLoader
from datetime import datetime
from typing import List, Dict
import os
import logging

logger = logging.getLogger(__name__)

def render_email(bullets: str, markets_rows: List[Dict],
                 out_path: str = "out/newsletter.html",
                 template_name: str = "email.html.j2") -> str:
    """
    Render newsletter to HTML using Jinja2 template.

    Args:
        bullets: Formatted string with top news bullets
        markets_rows: List of dicts with market data
        out_path: Output file path for HTML
        template_name: Jinja2 template filename

    Returns:
        Path to generated HTML file
    """
    try:
        # Ensure output directory exists
        os.makedirs(os.path.dirname(out_path), exist_ok=True)

        # Set up Jinja2 environment
        template_dir = os.path.join(os.path.dirname(__file__), "..", "templates")
        env = Environment(loader=FileSystemLoader(template_dir))

        # Load template
        template = env.get_template(template_name)

        # Parse bullets into list
        bullet_list = [line.strip() for line in bullets.strip().split("\n") if line.strip()]

        # Render template
        html = template.render(
            generated_at=datetime.now().strftime("%B %d, %Y"),
            bullets=bullet_list,
            markets=markets_rows,
            top_n=len(bullet_list)
        )

        # Write to file
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(html)

        logger.info(f"Newsletter rendered to: {out_path}")
        return out_path

    except Exception as e:
        logger.error(f"Error rendering email: {e}")
        # Fallback to simple HTML
        return _fallback_render(bullets, markets_rows, out_path)

def _fallback_render(bullets: str, markets_rows: List[Dict], out_path: str) -> str:
    """
    Fallback rendering when template is not available.

    Args:
        bullets: News bullets
        markets_rows: Market data
        out_path: Output path

    Returns:
        Path to generated file
    """
    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Global Sourcing Newsletter</title>
</head>
<body style="font-family: 'Segoe UI', Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px;">
    <h2>Global Sourcing | Plastics, Containers & Freight — Weekly Brief</h2>
    <p><em>Auto-generated on {datetime.now().strftime("%B %d, %Y")}</em></p>

    <h3>Top News</h3>
    <div style="margin-left: 20px;">
        {bullets.replace(chr(10), '<br>')}
    </div>

    <h3>Markets Snapshot</h3>
    <table border="1" cellpadding="6" cellspacing="0" style="border-collapse: collapse; width: 100%;">
        <tr style="background-color: #f0f0f0;">
            <th>Metric</th>
            <th>Current</th>
            <th>Δ 7d</th>
            <th>Note</th>
        </tr>
"""

    for row in markets_rows:
        html += f"""        <tr>
            <td>{row['name']}</td>
            <td>{row['curr']}</td>
            <td>{row['delta']}</td>
            <td>{row['note']}</td>
        </tr>
"""

    html += """    </table>

    <p style="font-size: 12px; color: #666; margin-top: 30px;">
        Sources: EIA (crude oil), FRED (PPI Plastics), Freightos FBX, Drewry WCI, various industry RSS feeds.
    </p>
</body>
</html>"""

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

    logger.info(f"Fallback newsletter rendered to: {out_path}")
    return out_path

def render_text_version(bullets: str, markets_rows: List[Dict],
                       out_path: str = "out/newsletter.txt") -> str:
    """
    Render plain text version of newsletter for email clients that don't support HTML.

    Args:
        bullets: News bullets
        markets_rows: Market data
        out_path: Output file path

    Returns:
        Path to generated text file
    """
    text = f"""GLOBAL SOURCING | PLASTICS, CONTAINERS & FREIGHT — WEEKLY BRIEF
================================================================
Generated: {datetime.now().strftime("%B %d, %Y")}

TOP NEWS
--------

{bullets}


MARKETS SNAPSHOT
----------------

"""

    # Format markets as aligned columns
    for row in markets_rows:
        text += f"{row['name']:<30} {row['curr']:<15} {row['delta']:<10} {row['note']}\n"

    text += """

---
Sources: EIA (crude oil), FRED (PPI Plastics), Freightos FBX, Drewry WCI
"""

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)

    logger.info(f"Text version rendered to: {out_path}")
    return out_path
