"""
Main runner: python pipeline/run.py --book <slug> [--skip-images] [--skip-generate]

Steps:
  1. generate manuscript (outline + chapters + verification)
  2. generate images (cover + interior)
  3. build ebook PDF
  4. build printable PDF
"""

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent))

from pipeline.generate import generate_manuscript
from pipeline.images import generate_images
from pipeline.build_book import build_ebook_pdf
from pipeline.build_printable import build_printable_pdf


def load_book(slug: str) -> dict:
    config_path = Path(__file__).parent.parent / "books.yaml"
    with open(config_path) as f:
        data = yaml.safe_load(f)
    for book in data["books"]:
        if book["slug"] == slug:
            return book
    raise ValueError(f"Book slug not found: {slug}. Available: {[b['slug'] for b in data['books']]}")


def main():
    parser = argparse.ArgumentParser(description="Generate and build a book.")
    parser.add_argument("--book", required=True, help="Book slug from books.yaml")
    parser.add_argument("--skip-generate", action="store_true", help="Skip manuscript generation (use existing)")
    parser.add_argument("--skip-images", action="store_true", help="Skip image generation (use existing)")
    args = parser.parse_args()

    book = load_book(args.book)
    output_dir = Path("output") / book["slug"]
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*60}")
    print(f"Book: {book['title']}")
    print(f"Output: {output_dir}")
    print(f"{'='*60}\n")

    # Step 1: Generate manuscript
    if not args.skip_generate:
        print("[1/4] Generating manuscript...")
        generate_manuscript(book, output_dir)
    else:
        print("[1/4] Skipping manuscript generation (--skip-generate)")

    # Load outline for image prompt generation
    outline_path = output_dir / "outline.json"
    if outline_path.exists():
        with open(outline_path) as f:
            outline = json.load(f)
    else:
        outline = [{"number": i, "title": f"Chapter {i}"} for i in range(1, 8)]

    # Step 2: Generate images
    if not args.skip_images:
        print("\n[2/4] Generating images...")
        image_paths = generate_images(book, outline, output_dir)
    else:
        print("[2/4] Skipping image generation (--skip-images)")
        images_dir = output_dir / "images"
        image_paths = {
            "cover_raw": images_dir / "cover_raw.jpg" if (images_dir / "cover_raw.jpg").exists() else None,
            "interior": []
        }

    # Step 3: Build ebook PDF
    print("\n[3/4] Building ebook PDF...")
    build_ebook_pdf(book, output_dir, image_paths)

    # Step 4: Build printable PDF
    print("\n[4/4] Building printable PDF...")
    build_printable_pdf(book, output_dir)

    print(f"\n{'='*60}")
    print(f"Done! Output in: {output_dir}/")
    print(f"  ebook.pdf      → upload to KDP")
    print(f"  printable.pdf  → upload to Etsy")
    print(f"  cover_raw.jpg  → use for KDP cover + Etsy thumbnail")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
