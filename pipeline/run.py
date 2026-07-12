"""
Main runner: python pipeline/run.py --book <slug> [options]

Steps:
  1. Generate manuscript (outline + chapters + verification)
  2. Generate images (cover + interior)
  3. Build ebook PDF
  4. Generate metadata (KDP copy)
  5. Extract/load brand (style consistency)

Skipped by default (use --printable / --listing-photos to enable):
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
from pipeline.build_printable import build_printable_pdf, rerender_pdf
from pipeline.metadata import generate_metadata
from pipeline.branding import extract_and_save_brand, brand_context_for_prompts
from pipeline.listing_photos import generate_listing_photos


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
    parser.add_argument("--skip-generate", action="store_true", help="Skip manuscript generation")
    parser.add_argument("--skip-images", action="store_true", help="Skip cover + interior image generation")
    parser.add_argument("--skip-metadata", action="store_true", help="Skip metadata generation")
    parser.add_argument("--printable", action="store_true", help="Build printable PDF (skipped by default)")
    parser.add_argument("--listing-photos", action="store_true", help="Generate listing photos via Ideogram (skipped by default)")
    parser.add_argument("--test-printable", action="store_true", help="Render only 3 printable pages (fast test)")
    parser.add_argument("--rerender-printable", action="store_true", help="Re-render printable from existing spec (no API calls)")
    args = parser.parse_args()

    book = load_book(args.book)
    if args.test_printable:
        book = dict(book)
        book["companion_printable"] = dict(book["companion_printable"])
        book["companion_printable"]["pages"] = 3
    output_dir = Path("output") / book["slug"]
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load existing brand context (empty strings if first book in this niche)
    brand_ctx = brand_context_for_prompts(book)

    print(f"\n{'='*60}")
    print(f"Book: {book['title']}")
    print(f"Author: {book['author']}")
    print(f"Output: {output_dir}")
    if brand_ctx["chapter_addendum"]:
        print(f"Brand: loaded existing brand for {book['author']} / {book['niche']}")
    print(f"{'='*60}\n")

    total_steps = 5
    step = 0

    def step_header(label: str) -> None:
        nonlocal step
        step += 1
        print(f"\n[{step}/{total_steps}] {label}")

    # Step 1: Generate manuscript
    step_header("Generating manuscript...")
    if not args.skip_generate:
        generate_manuscript(book, output_dir, brand_addendum=brand_ctx["chapter_addendum"])
    else:
        print("  Skipped (--skip-generate)")

    # Load outline (needed for image prompts)
    outline_path = output_dir / "outline.json"
    if outline_path.exists():
        with open(outline_path) as f:
            outline = json.load(f)
    else:
        outline = [{"number": i, "title": f"Chapter {i}"} for i in range(1, 8)]

    # Step 2: Generate cover + interior images
    wants_interior = book.get("interior_images", True)
    step_header(f"Generating images (interior_images={wants_interior})...")
    if not args.skip_images:
        image_paths = generate_images(book, outline, output_dir)
    else:
        print("  Skipped (--skip-images)")
        images_dir = output_dir / "images"
        image_paths = {
            "cover_raw": images_dir / "cover_raw.jpg" if (images_dir / "cover_raw.jpg").exists() else None,
            "interior": []
        }

    # Step 3: Build ebook PDF
    step_header("Building ebook PDF...")
    build_ebook_pdf(book, output_dir, image_paths)

    # Step 4: Generate metadata
    step_header("Generating KDP metadata...")
    if not args.skip_metadata:
        generate_metadata(book, output_dir)
    else:
        print("  Skipped (--skip-metadata)")

    # Step 5: Extract + save brand
    step_header("Extracting brand identity...")
    extract_and_save_brand(book, output_dir)

    # Optional: Build printable PDF
    if args.rerender_printable:
        print("\n[optional] Re-rendering printable from existing spec...")
        rerender_pdf(output_dir / "printable_spec.json", output_dir / "printable.pdf", book)
    elif args.printable or args.test_printable:
        count = book.get("companion_printable", {}).get("pages", 8)
        if args.test_printable:
            count = 3
        print(f"\n[optional] Building printable PDF ({count} pages)...")
        build_printable_pdf(book, output_dir, brand_addendum=brand_ctx["printable_addendum"])

    # Optional: Generate listing photos
    if args.listing_photos:
        print("\n[optional] Generating listing photos...")
        generate_listing_photos(book, output_dir)

    print(f"\n{'='*60}")
    print(f"Done! Output in: {output_dir}/")
    print(f"")
    print(f"  KDP upload:")
    print(f"    ebook.pdf          → manuscript")
    print(f"    images/cover.jpg   → cover image")
    print(f"    metadata.md        → copy-paste guide")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
