"""
Saves and loads brand identity per author/niche for consistency across books.

Brand is captured in two places during generation:
  - generate.py writes output_dir/voice_card.txt  (writing voice, captured post-chapters)
  - build_printable.py writes output_dir/style_card.txt  (visual style, captured post-HTML)

extract_and_save_brand() reads both and merges into brands/{author}_{niche}.json.
Future books load this and inject it into chapter + printable prompts.
"""

import json
import os
import re
from pathlib import Path
from typing import Optional

import anthropic

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

BRANDS_DIR = Path("brands")


def brand_path(author: str, niche: str) -> Path:
    slug = f"{author.lower().replace(' ', '_')}_{niche.replace('-', '_')}"
    return BRANDS_DIR / f"{slug}.json"


def load_brand(book: dict) -> Optional[dict]:
    path = brand_path(book["author"], book["niche"])
    if path.exists():
        return json.loads(path.read_text())
    return None


def extract_and_save_brand(book: dict, output_dir: Path) -> dict:
    """Read voice_card.txt + style_card.txt and save as brand JSON."""
    BRANDS_DIR.mkdir(exist_ok=True)

    brand_card_path = output_dir / "brand_card.txt"
    if not brand_card_path.exists():
        print("  No brand_card.txt found — skipping brand save")
        return {}

    brand_card = brand_card_path.read_text().strip()

    prompt = f"""Synthesize a brand identity file for this author and niche.

Author: {book['author']}
Niche: {book['niche']}

BRAND CARD (writing voice + visual style):
{brand_card}

Return JSON only:
{{
  "author": "{book['author']}",
  "niche": "{book['niche']}",
  "voice_card": "3-sentence description of the writing voice to reuse",
  "visual_style_summary": "2-3 sentences describing the visual aesthetic, palette, and feel",
  "primary_color": "#hex",
  "accent_color": "#hex",
  "background_color": "#hex",
  "chapter_prompt_addendum": "Instruction to add to chapter-writing prompts so future books match this voice. E.g. 'Write in a direct, validating tone. Short paragraphs...'",
  "printable_prompt_addendum": "Instruction to add to printable design prompts so future printables match this visual style. Include palette and feel.",
  "cover_prompt_addendum": "Instruction for cover image prompts to stay consistent with this visual identity."
}}"""

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = response.content[0].text.strip()
    match = re.search(r'\{.*\}', raw, re.DOTALL)
    if not match:
        print("  Warning: could not parse brand JSON")
        return {}

    brand = json.loads(match.group())
    path = brand_path(book["author"], book["niche"])
    path.write_text(json.dumps(brand, indent=2))
    print(f"  Brand saved: {path}")
    return brand


def brand_context_for_prompts(book: dict) -> dict:
    """
    Returns prompt addenda to inject into generation prompts.
    Keys: chapter_addendum, printable_addendum, cover_addendum (all str, empty if no brand).
    """
    brand = load_brand(book)
    if not brand:
        return {"chapter_addendum": "", "printable_addendum": "", "cover_addendum": ""}

    return {
        "chapter_addendum": brand.get("chapter_prompt_addendum", ""),
        "printable_addendum": brand.get("printable_prompt_addendum", ""),
        "cover_addendum": brand.get("cover_prompt_addendum", ""),
    }


# Keep old name as alias for any existing call sites
def brand_context_for_prompt(book: dict) -> str:
    ctx = brand_context_for_prompts(book)
    return ctx["chapter_addendum"]
