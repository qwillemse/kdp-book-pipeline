# KDP Book Pipeline

An automated pipeline that generates, formats, and publishes niche how-to books on Amazon Kindle Direct Publishing (KDP).

Given a book config (title, niche, target length), the pipeline produces a publish-ready ebook with zero manual writing.

## What it does

```
books.yaml → outline → chapters → verification → manuscript → cover → PDF → metadata
```

1. **Outline** — Claude Sonnet generates a chapter-by-chapter outline tailored to the niche and target word count
2. **Chapters** — Claude Haiku writes each chapter sequentially, with context from the previous chapter
3. **Verification** — Broad scan flags weak chapters for deep review; cross-manuscript check catches consistency issues
4. **Cover** — Ideogram generates a photorealistic cover image; Python composites title/author text with niche-specific color branding
5. **Ebook PDF** — ReportLab assembles the manuscript into a KDP-ready PDF
6. **Metadata** — Claude generates KDP title, description, keywords, author bio, and categories from the outline
7. **Brand extraction** — Voice and style card saved per author/niche for consistency across books in a series

## Stack

- **Claude Sonnet 4.6** — outline, metadata, cross-manuscript verification
- **Claude Haiku 4.5** — chapter writing, summarization, broad scan
- **Ideogram v2** — cover image generation
- **ReportLab** — PDF assembly
- **Pillow** — cover image compositing
- **PyMuPDF** — PDF utilities

## Books published

| Title | Author | Niche |
|---|---|---|
| The ADHD Daily Focus System | Alex Harper | ADHD Productivity |
| The ADHD Evening Routine Playbook | Alex Harper | ADHD Productivity |
| Backyard Chickens: The Complete Beginner's Guide | Clara Meadows | Homesteading |
| Cold Plunge at Home: The Beginner's Protocol | James Frost | Health & Wellness |
| Van Life After 50: The Practical Roadmap | Dale Harmon | Van Life |

## Usage

```bash
# Set up
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # add ANTHROPIC_API_KEY and IDEOGRAM_API_KEY

# Generate a book
python pipeline/run.py --book adhd-daily-focus-system

# Skip steps you've already run
python pipeline/run.py --book adhd-daily-focus-system --skip-generate --skip-images
```

## Output

```
output/adhd-daily-focus-system/
├── ebook.pdf          # KDP manuscript upload
├── cover.jpg          # KDP cover upload (1600x2560px)
├── images/cover_raw.jpg
├── manuscript.md
├── outline.json
├── metadata.json
├── metadata.md        # Copy-paste guide for KDP upload
└── brand_card.txt     # Voice + style for series consistency
```

## Config

Books are defined in `books.yaml`:

```yaml
books:
  - slug: adhd-daily-focus-system
    title: "The ADHD Daily Focus System: A Practical Guide for Adults"
    subtitle: "Stop Fighting Your Brain and Start Working With It"
    niche: adhd-productivity
    author: "Alex Harper"
    interior_images: false
    target_words: 18000
    price_ebook: 4.99
    kdp_categories:
      - "Self-Help > Personal Transformation"
```

## Quality checks

The pipeline includes several anti-AI-tell measures baked into the prompts:

- Em dash limit (max 2 per chapter — down from ~140 without the rule)
- Banned phrases: "delve", "nuanced", "leverage", "transformative", "toolkit", "journey"
- No fake credentials in author bio or description
- No rhetorical chapter openers
- No summary repetition at section ends

## Notes

- All content is AI-generated and disclosed as such on KDP (required)
- Pen names are fictional; no credentials are claimed
- `.env` and `output/` are gitignored
