"""
Generates KDP publishing metadata.
Output saved to output/{slug}/metadata.json and metadata.md (human-readable).
"""

import anthropic
import json
import os
import re
from pathlib import Path

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


def generate_metadata(book: dict, output_dir: Path) -> dict:
    # Load outline for richer description
    outline_path = output_dir / "outline.json"
    outline_text = ""
    if outline_path.exists():
        outline = json.loads(outline_path.read_text())
        outline_text = "\n".join(
            f"  Ch {c['number']}: {c['title']}" for c in outline
        )

    prompt = f"""You are an expert Amazon KDP seller. Generate complete publishing metadata for this book.

BOOK:
Title: {book['title']}
Subtitle: {book['subtitle']}
Author: {book['author']}
Niche: {book['niche']}
Target audience: adults searching for practical how-to advice
KDP categories: {book['kdp_categories']}
Ebook price: ${book['price_ebook']}
Expert persona: {book['expert_persona']}

CHAPTER OUTLINE:
{outline_text if outline_text else "(not available)"}

Writing rules for all text fields:
- AVOID em dashes (—). Use commas, parentheses, or rewrite the sentence instead. Max 1-2 total.
- AVOID: "delve", "nuanced", "leverage", "transformative", "game-changer", "journey", "toolkit"
- No fake credentials — do not claim certifications, licenses, or specific years of experience
- Write like a human, not a copywriter. Direct, specific, no hype.

Generate the following. Return ONLY valid JSON matching this exact structure:

{{
  "kdp": {{
    "title": "exact title as it appears on KDP (max 200 chars)",
    "subtitle": "subtitle (max 200 chars)",
    "description": "Full KDP book description (1500-2000 chars). Use HTML: <p>, <b>, <ul>, <li>. Start with a hook that speaks directly to the reader's frustration. Include: what problem this solves, who it's for, what's inside (bullet list of key chapters/topics based on the outline above), a strong CTA. No cheesy salesy language. Do NOT mention companion printables, worksheets, or downloads. Do NOT claim the author has specific certifications, licenses, or exact years of experience.",
    "keywords": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5", "keyword6", "keyword7"],
    "author_bio": "Short author bio (150-200 chars). First person. Warm, credible, specific to niche. IMPORTANT: Do NOT claim specific certifications, licenses, or exact years of experience. Instead use vague but credible framing like 'spent years researching', 'passionate about', 'has helped people with', 'deep interest in'.",
    "categories": {book['kdp_categories']},
    "ai_disclosure": true
  }}
}}"""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=3000,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response.content[0].text.strip()
    match = re.search(r'\{.*\}', raw, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON in metadata response: {raw[:200]}")
    metadata = json.loads(match.group())

    # Save JSON
    meta_path = output_dir / "metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2))

    # Save human-readable markdown
    md = _format_metadata_md(book, metadata)
    md_path = output_dir / "metadata.md"
    md_path.write_text(md)

    print(f"  Metadata saved: {meta_path}")
    print(f"  Upload guide:   {md_path}")
    return metadata


def _format_metadata_md(book: dict, meta: dict) -> str:
    kdp = meta["kdp"]

    return f"""# Publishing Metadata — {book['title']}

---

## KDP (Amazon Kindle Direct Publishing)

**Title:** {kdp['title']}
**Subtitle:** {kdp['subtitle']}
**Author:** {book['author']}
**Ebook price:** ${book['price_ebook']}
**Paperback price:** ${book['price_paperback']}
**AI disclosure:** Yes (check the box)

### Description (paste into KDP description field):
{kdp['description']}

### 7 Keywords (one per field):
{chr(10).join(f"{i+1}. {kw}" for i, kw in enumerate(kdp['keywords']))}

### Categories:
{chr(10).join(f"- {c}" for c in kdp['categories'])}

### Author Bio:
{kdp['author_bio']}

---

## Upload Checklist

- [ ] Upload ebook.pdf as manuscript
- [ ] Upload images/cover.jpg as cover
- [ ] Fill title, subtitle, author
- [ ] Paste description
- [ ] Enter 7 keywords
- [ ] Select 2 categories
- [ ] Set price ${book['price_ebook']}
- [ ] Check AI-generated content disclosure box
- [ ] Preview on Kindle Previewer
- [ ] Publish
"""
