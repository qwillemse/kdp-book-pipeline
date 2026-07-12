"""
Generates Etsy listing photos directly from the printable PDF.
No AI images — screenshots of the actual product are more accurate,
match the brand, and show buyers exactly what they're getting.

Produces 5 images:
  01_cover.jpg        — cover page full bleed
  02_daily_page.jpg   — first content page
  03_spread.jpg       — two pages side by side
  04_closeup.jpg      — top-left crop of a content page (zoomed in)
  05_third_page.jpg   — a later page to show variety
"""

from pathlib import Path
import fitz  # PyMuPDF
from PIL import Image
import io


# Resolution for rendering — 150 dpi is enough for Etsy (max 3000px wide)
RENDER_DPI = 150
ZOOM = RENDER_DPI / 72  # PDF points → pixels


def render_page(pdf: fitz.Document, page_num: int) -> "fitz.Pixmap":
    page = pdf[page_num]
    mat = fitz.Matrix(ZOOM, ZOOM)
    return page.get_pixmap(matrix=mat, alpha=False)


def pix_to_pil(pix: "fitz.Pixmap") -> Image.Image:
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def pil_to_path(img: Image.Image, path: Path) -> None:
    img.save(str(path), "JPEG", quality=92)


def spread(left: "fitz.Pixmap", right: "fitz.Pixmap") -> Image.Image:
    """Combine two pages side by side with a thin white gap."""
    gap = 20
    l = pix_to_pil(left)
    r = pix_to_pil(right)
    w = l.width + r.width + gap
    h = max(l.height, r.height)
    combined = Image.new("RGB", (w, h), (255, 255, 255))
    combined.paste(l, (0, 0))
    combined.paste(r, (l.width + gap, 0))
    return combined


def crop_top(pix: "fitz.Pixmap", fraction: float = 0.5) -> Image.Image:
    """Crop top half of a page for a close-up shot."""
    img = pix_to_pil(pix)
    h = int(img.height * fraction)
    return img.crop((0, 0, img.width, h))


def generate_listing_photos(book: dict, output_dir: Path) -> list[Path]:
    pdf_path = output_dir / "printable.pdf"
    if not pdf_path.exists():
        raise FileNotFoundError(f"printable.pdf not found: {pdf_path}")

    photos_dir = output_dir / "listing_photos"
    photos_dir.mkdir(exist_ok=True)

    pdf = fitz.open(str(pdf_path))
    total = len(pdf)
    print(f"  Printable has {total} pages")

    # Page indices to use — clamp to available pages
    cover_idx = 0
    page1_idx = min(1, total - 1)
    page2_idx = min(2, total - 1)
    page3_idx = min(max(total // 3, 3), total - 1)

    paths = []

    # 01 — cover page
    print("  Rendering cover page...")
    pix = render_page(pdf, cover_idx)
    p = photos_dir / "01_cover.jpg"
    pil_to_path(pix_to_pil(pix), p)
    paths.append(p)

    # 02 — first content page
    print("  Rendering first content page...")
    pix = render_page(pdf, page1_idx)
    p = photos_dir / "02_daily_page.jpg"
    pil_to_path(pix_to_pil(pix), p)
    paths.append(p)

    # 03 — two-page spread
    print("  Rendering page spread...")
    left = render_page(pdf, page1_idx)
    right = render_page(pdf, page2_idx)
    p = photos_dir / "03_spread.jpg"
    pil_to_path(spread(left, right), p)
    paths.append(p)

    # 04 — close-up crop (top half of page 1)
    print("  Rendering close-up...")
    pix = render_page(pdf, page1_idx)
    p = photos_dir / "04_closeup.jpg"
    pil_to_path(crop_top(pix, fraction=0.5), p)
    paths.append(p)

    # 05 — a later page to show variety
    print("  Rendering variety page...")
    pix = render_page(pdf, page3_idx)
    p = photos_dir / "05_variety_page.jpg"
    pil_to_path(pix_to_pil(pix), p)
    paths.append(p)

    pdf.close()
    print(f"  Listing photos saved to: {photos_dir}")
    return paths
