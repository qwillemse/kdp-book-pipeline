"""
Image generation via Ideogram API.
Generates cover image + interior diagrams for a book.
"""

import anthropic
import json
import os
import re
import requests
from pathlib import Path

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
IDEOGRAM_API_KEY = os.environ.get("IDEOGRAM_API_KEY", "")
IDEOGRAM_URL = "https://api.ideogram.ai/generate"


def generate_image_prompts(book: dict, outline: list[dict]) -> dict:
    """Ask Claude to write the image prompts based on book content."""
    chapters_text = "\n".join(f"Ch {c['number']}: {c['title']}" for c in outline)

    prompt = f"""You are creating image generation prompts for a how-to book.

Book: "{book['title']}"
Subtitle: "{book['subtitle']}"
Niche: {book['niche']}
Chapters:
{chapters_text}

Generate:
1. One COVER background image prompt — photorealistic photography style, high quality, professional.
   The image will have title text overlaid on top by a separate design step, so:
   - NO text, NO words, NO letters, NO labels anywhere in the image
   - Think professional stock photography: clean, bright, well-lit, high contrast
   - Subject should be the central theme of the book (e.g. for a chicken book: close-up of chickens in a sunny backyard)
   - Style: "professional stock photo, natural lighting, sharp focus, vibrant colors, 4k, photorealistic" — NOT illustration, NOT flat design
   - The top 30% of the image should be relatively uncluttered (sky, blurred background, solid surface) to leave room for the title bar

2. Three INTERIOR illustration prompts — flat, minimal illustrations that visually represent a concept from the book.
   CRITICAL RULES for interior images:
   - ABSOLUTELY NO TEXT, NO WORDS, NO LETTERS, NO NUMBERS, NO LABELS anywhere in the image
   - Use pure visual metaphors only (shapes, icons, figures, symbols)
   - Flat vector illustration style, 2-3 colors maximum
   - Think simple icon/symbol-based visuals, NOT infographics or diagrams with labels
   - Example good prompt: "flat minimal illustration of a brain with a bright spotlight shining on one area, muted blue and orange palette, white background, no text"
   - Example bad prompt: "diagram showing task prioritization steps with labels" — this will produce garbled text

Return JSON only:
{{
  "cover": "detailed image prompt here",
  "interior": [
    {{"chapter": 2, "concept": "brief description", "prompt": "detailed image prompt — NO TEXT NO WORDS"}},
    {{"chapter": 4, "concept": "brief description", "prompt": "detailed image prompt — NO TEXT NO WORDS"}},
    {{"chapter": 6, "concept": "brief description", "prompt": "detailed image prompt — NO TEXT NO WORDS"}}
  ]
}}"""

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = response.content[0].text.strip()
    raw = re.sub(r"^```(?:json)?\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    return json.loads(raw)


def call_ideogram(prompt: str, aspect_ratio: str = "ASPECT_2_3") -> bytes:
    """Call Ideogram API and return raw image bytes."""
    headers = {
        "Api-Key": IDEOGRAM_API_KEY,
        "Content-Type": "application/json"
    }
    payload = {
        "image_request": {
            "prompt": prompt,
            "model": "V_2A",
            "aspect_ratio": aspect_ratio,
            "magic_prompt_option": "OFF"  # Use prompt exactly as written
        }
    }
    response = requests.post(IDEOGRAM_URL, headers=headers, json=payload, timeout=60)
    if not response.ok:
        raise RuntimeError(f"Ideogram {response.status_code}: {response.text}")
    response.raise_for_status()
    data = response.json()
    image_url = data["data"][0]["url"]

    img_response = requests.get(image_url, timeout=30)
    img_response.raise_for_status()
    return img_response.content


def generate_images(book: dict, outline: list[dict], output_dir: Path) -> dict:
    """Generate and save all images for a book. Returns paths dict."""
    images_dir = output_dir / "images"
    images_dir.mkdir(exist_ok=True)

    print("  Generating image prompts...")
    prompts = generate_image_prompts(book, outline)

    prompts_path = output_dir / "image_prompts.json"
    prompts_path.write_text(json.dumps(prompts, indent=2))

    paths = {}

    # Cover image (portrait 2:3 ratio for KDP)
    print("  Generating cover image...")
    cover_bytes = call_ideogram(prompts["cover"], aspect_ratio="ASPECT_2_3")
    cover_path = images_dir / "cover_raw.jpg"
    cover_path.write_bytes(cover_bytes)

    # Upscale to KDP recommended size (1600x2560) using high-quality LANCZOS
    from PIL import Image as PILImage
    import io
    cover_img = PILImage.open(io.BytesIO(cover_bytes))
    kdp_size = (1600, 2560)
    cover_img_upscaled = cover_img.resize(kdp_size, PILImage.LANCZOS)
    cover_img_upscaled.save(str(cover_path), "JPEG", quality=95)
    print(f"    Saved: {cover_path} (upscaled to {kdp_size[0]}x{kdp_size[1]}px for KDP)")
    paths["cover_raw"] = cover_path

    # Interior images (landscape for page layout) — skip if book opts out
    paths["interior"] = []
    if not book.get("interior_images", True):
        print("  Skipping interior images (interior_images: false)")
        return paths

    for i, img_def in enumerate(prompts["interior"]):
        print(f"  Generating interior image {i+1}/3: {img_def['concept']}")
        img_bytes = call_ideogram(img_def["prompt"], aspect_ratio="ASPECT_4_3")
        img_path = images_dir / f"interior_{i+1}.jpg"
        img_path.write_bytes(img_bytes)
        paths["interior"].append({
            "path": img_path,
            "chapter": img_def["chapter"],
            "concept": img_def["concept"]
        })
        print(f"    Saved: {img_path}")

    return paths
