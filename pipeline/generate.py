"""
Content generation pipeline: outline -> chapters -> verification -> manuscript
"""

import anthropic
import json
import os
import re
import time
from pathlib import Path
from typing import Optional

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

OUTLINE_MODEL = "claude-sonnet-4-6"
CHAPTER_MODEL = "claude-haiku-4-5-20251001"
REVIEW_MODEL = "claude-haiku-4-5-20251001"
VERIFY_MODEL = "claude-sonnet-4-6"   # full-manuscript verify needs stronger reasoning


def generate_outline(book: dict) -> list[dict]:
    prompt = f"""You are creating a detailed chapter outline for a practical how-to book.

Title: {book['title']}
Subtitle: {book['subtitle']}
Target audience: adults searching for practical, actionable advice
Target length: ~{book['target_pages']} pages (~{book['target_words']} words)
Expert voice: {book['expert_persona']}

Create a chapter outline. Each chapter must have:
- A specific, benefit-driven title (not generic like "Introduction")
- 4-6 concrete key points that will be covered
- Approximate word count

Rules:
- No fluff chapters. Every chapter solves a real problem or teaches a real skill.
- Chapter 1 should hook the reader by addressing their biggest frustration.
- Last chapter should leave them with a clear next action.
- Total word count across all chapters should equal ~{book['target_words']}.

Return ONLY valid JSON in this exact format:
{{
  "chapters": [
    {{
      "number": 1,
      "title": "Chapter title here",
      "key_points": ["point 1", "point 2", "point 3", "point 4"],
      "word_count": 1800
    }}
  ]
}}"""

    for attempt in range(3):
        response = client.messages.create(
            model=OUTLINE_MODEL,
            max_tokens=8000,
            messages=[{"role": "user", "content": prompt}]
        )
        raw = response.content[0].text.strip()
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if not match:
            if attempt < 2:
                print(f"  Outline: no JSON found, retrying ({attempt+1}/3)...")
                time.sleep(2)
                continue
            raise ValueError(f"No JSON found in outline response: {raw[:200]}")
        try:
            data = json.loads(match.group())
            return data["chapters"]
        except json.JSONDecodeError as e:
            if attempt < 2:
                print(f"  Outline: JSON parse error ({e}), retrying ({attempt+1}/3)...")
                time.sleep(2)
                continue
            raise


def summarize_chapter(chapter_text: str, chapter_title: str) -> str:
    response = client.messages.create(
        model=REVIEW_MODEL,
        max_tokens=200,
        messages=[{
            "role": "user",
            "content": f"Summarize this chapter in 2-3 sentences for context continuity:\n\nChapter: {chapter_title}\n\n{chapter_text[:3000]}"
        }]
    )
    return response.content[0].text.strip()


def generate_chapter(book: dict, chapter: dict, outline: list[dict], previous_summary: Optional[str], brand_addendum: str = "") -> str:
    outline_text = "\n".join(
        f"  Ch {c['number']}: {c['title']}" for c in outline
    )

    prior_context = ""
    if previous_summary:
        prior_context = f"\nThe previous chapter covered: {previous_summary}\nContinue naturally from that — no need to recap it.\n"

    prompt = f"""{book['expert_persona']}

You are writing Chapter {chapter['number']} of "{book['title']}".

Full book outline (for context):
{outline_text}
{prior_context}
This chapter: "{chapter['title']}"
Key points to cover:
{chr(10).join(f"- {p}" for p in chapter['key_points'])}

Target length: ~{chapter['word_count']} words

Writing rules:
- Write directly — no "In this chapter we will..." preamble
- Use specific, concrete examples and scenarios
- No filler phrases: "it's important to note", "in conclusion", "as we've seen", "the good news is", "the bad news is"
- Vary sentence length. Short punchy sentences mixed with longer ones.
- If you reference tools, techniques, or frameworks, give them real names or invent memorable ones
- End sections naturally — do NOT summarise what you just said. Trust the reader.
- End with a natural transition or a concrete action the reader can take now
- Write in markdown (use ## for section headers within the chapter, **bold** for key terms)
- Do NOT open chapters or sections with a rhetorical question
- Do NOT use "whether you're X or Y" constructions
- Do NOT overuse three-part lists — mix in regular prose paragraphs
- AVOID em dashes (—). Use commas, parentheses, or rewrite the sentence instead. Max 2 per chapter.
- AVOID: "it's worth noting", "it's important to", "delve", "nuanced", "leverage", "transformative", "toolkit", "roadmap", "journey", "game-changer", "building blocks"
- AVOID hedging every claim with "may", "might", "often", "many" — be direct and specific
{brand_addendum}"""

    response = client.messages.create(
        model=CHAPTER_MODEL,
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}]
    )
    return response.content[0].text.strip()


def broad_verify_chapters(chapters: list[dict]) -> list[int]:
    """
    Broad pass: read all chapter summaries and return chapter numbers that seem weak.
    One cheap Haiku call. Only flagged chapters get deep verification.
    """
    summaries = "\n".join(
        f"Ch{c['number']} — {c['title']}: {c.get('summary', c['text'][:200])}"
        for c in chapters
    )
    prompt = f"""You are a book editor doing a quick triage scan.

Read these chapter summaries and identify any that seem problematic — padded, vague, off-tone, or repetitive relative to other chapters.

{summaries}

Reply with ONLY the chapter numbers that need deeper review, comma-separated.
If none need review, reply: NONE
Example: 2, 5, 7"""

    response = client.messages.create(
        model=REVIEW_MODEL,
        max_tokens=50,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = response.content[0].text.strip()
    if raw.upper() == "NONE" or not raw:
        return []
    return [int(n.strip()) for n in raw.split(",") if n.strip().isdigit()]


def deep_verify_chapter(chapter_text: str, chapter_title: str) -> dict:
    """Deep verify a single chapter that was flagged by broad scan."""
    prompt = f"""Review this book chapter in detail. Chapter: "{chapter_title}"

Look for:
- Filler phrases ("it's important to note", "in conclusion", "as mentioned earlier")
- Repetition: same point made twice in different words
- Vague advice with no actionable specifics
- Padding paragraphs that add length but no value
- Overuse of "Additionally," / "Furthermore," / "Moreover,"

First line must be exactly PASS or FAIL.
Then list any issues found, one per line starting with "-".

Chapter:
{chapter_text[:4000]}"""

    response = client.messages.create(
        model=REVIEW_MODEL,
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = response.content[0].text.strip()
    lines = raw.splitlines()
    passed = lines[0].strip().upper().startswith("PASS")
    issues = [l.lstrip("- ").strip() for l in lines[1:] if l.strip().startswith("-")]
    return {"passed": passed, "issues": issues}


def fix_chapter(chapter_text: str, issues: list[str], chapter_title: str) -> str:
    issues_text = "\n".join(f"- {i}" for i in issues)
    prompt = f"""Rewrite this book chapter to fix the following issues:
{issues_text}

Keep all the substantive content and advice. Only fix the writing quality problems listed.
Return only the rewritten chapter text, no commentary.

Chapter: "{chapter_title}"

{chapter_text}"""

    response = client.messages.create(
        model=CHAPTER_MODEL,
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}]
    )
    return response.content[0].text.strip()


def verify_manuscript(book: dict, chapters: list[dict], output_dir: Path) -> list[dict]:
    """
    Single consolidated cross-manuscript check using chapter summaries (not full text).
    Returns list of {chapter_number, issue} dicts. Saves verify_report.md.
    Also does cheap word-count check via code (no LLM needed).
    """
    # Code check: word count
    total_words = sum(len(ch["text"].split()) for ch in chapters)
    target = book["target_words"]
    word_pct = total_words / target * 100
    word_note = f"Word count: {total_words:,} / {target:,} ({word_pct:.0f}%)"
    print(f"    {word_note}")

    # Build summaries for each chapter (already short — reuse summarize output)
    summaries = "\n".join(
        f"Ch {ch['number']} — {ch['title']}:\n{ch.get('summary', ch['text'][:300])}"
        for ch in chapters
    )

    prompt = f"""You are a book editor reviewing a how-to book for quality issues.

Book: "{book['title']}"
Niche: {book['niche']}

Here are summaries of all chapters:
{summaries}

Check for these cross-chapter problems only:
1. CONTRADICTION — the same topic is described differently in two chapters (e.g. "do X" in ch2, "don't do X" in ch5)
2. REPETITION — the same specific technique or tip appears in multiple chapters unnecessarily
3. TONE DRIFT — a chapter sounds noticeably different from the overall voice
4. GAP — something promised in the book outline or intro that is never delivered

First line must be exactly PASS or FAIL.
Then list issues as: Ch<N>: <type>: <one sentence description>
Only flag real problems — a PASS with no issues is fine."""

    response = client.messages.create(
        model=VERIFY_MODEL,
        max_tokens=600,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = response.content[0].text.strip()
    lines = raw.splitlines()
    passed = lines[0].strip().upper().startswith("PASS")

    issues = []
    for line in lines[1:]:
        line = line.strip().lstrip("- ")
        if line.startswith("Ch"):
            # parse "Ch3: REPETITION: same tip about..."
            parts = line.split(":", 2)
            try:
                ch_num = int(parts[0].replace("Ch", "").strip())
                issue_type = parts[1].strip() if len(parts) > 1 else "ISSUE"
                desc = parts[2].strip() if len(parts) > 2 else line
                issues.append({"chapter_number": ch_num, "type": issue_type, "description": desc})
            except (ValueError, IndexError):
                issues.append({"chapter_number": 0, "type": "GENERAL", "description": line})

    # Save report
    report_lines = [
        f"# Manuscript Verification — {book['title']}\n",
        f"**{word_note}**",
        f"**Overall: {'PASS' if passed else 'FAIL — issues below'}**\n",
    ]
    if issues:
        report_lines.append("## Issues\n")
        for i in issues:
            report_lines.append(f"- Ch{i['chapter_number']} [{i['type']}]: {i['description']}")
    else:
        report_lines.append("No cross-chapter issues found.")

    (output_dir / "verify_report.md").write_text("\n".join(report_lines))
    print(f"    Cross-chapter check: {'PASS' if passed else f'FAIL — {len(issues)} issue(s)'}")
    return issues


def fix_manuscript_issue(chapters: list[dict], issue: dict) -> list[dict]:
    """Targeted rewrite of a single chapter to address one cross-chapter issue."""
    ch_num = issue["chapter_number"]
    if ch_num == 0:
        return chapters  # GENERAL issue, skip targeted fix

    ch = next((c for c in chapters if c["number"] == ch_num), None)
    if not ch:
        return chapters

    prompt = f"""Rewrite this book chapter to fix one specific issue.

Issue: [{issue['type']}] {issue['description']}

Fix only what's needed to address this issue. Keep all other content intact.
Return only the rewritten chapter, no commentary.

Chapter: "{ch['title']}"

{ch['text']}"""

    response = client.messages.create(
        model=CHAPTER_MODEL,
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}]
    )
    ch["text"] = response.content[0].text.strip()
    return chapters


def capture_voice_card(book: dict, chapters: list[dict]) -> str:
    """
    After all chapters are written, ask the model to describe the writing voice
    in 3 sentences. Saved into the brand file for future books by same author.
    """
    sample = "\n\n---\n\n".join(ch["text"][:500] for ch in chapters[:3])
    response = client.messages.create(
        model=REVIEW_MODEL,
        max_tokens=200,
        messages=[{"role": "user", "content": f"""Read these opening excerpts from a how-to book and describe the author's writing voice in exactly 3 sentences. Focus on: tone, sentence style, how they address the reader, and what makes the voice distinctive.

{sample}

Return only the 3-sentence voice description — no intro, no labels."""}]
    )
    return response.content[0].text.strip()


def generate_printable_brief(book: dict, chapters: list[dict], outline: list[dict]) -> str:
    """
    After the manuscript is written, produce a short brief that ties the book's
    actual content to daily practice. Passed to the printable template generator
    so it designs sections grounded in what the book teaches.
    """
    # Use chapter summaries to keep this prompt small
    chapter_summaries = "\n".join(
        f"Ch{c['number']} — {c['title']}: {c.get('summary', '')}"
        for c in chapters
    )

    response = client.messages.create(
        model=REVIEW_MODEL,
        max_tokens=400,
        messages=[{"role": "user", "content": f"""This book was just written:

Title: "{book['title']}"
Subtitle: "{book['subtitle']}"

Chapter summaries:
{chapter_summaries}

Write a brief (150-200 words) for a companion daily planner. Answer:
1. What are the 3-5 core concepts or frameworks this book introduces that readers should practice daily?
2. What would someone using this book actually want to track, reflect on, or plan each day?
3. What vocabulary or terms from the book should appear in the planner to make it feel connected?

Be specific to this book's actual content — not generic productivity advice.
Return only the brief, no headers."""}]
    )
    return response.content[0].text.strip()


def generate_manuscript(book: dict, output_dir: Path, brand_addendum: str = "") -> Path:
    print(f"Generating outline for: {book['title']}")
    outline = generate_outline(book)

    outline_path = output_dir / "outline.json"
    outline_path.write_text(json.dumps(outline, indent=2))
    print(f"  Outline: {len(outline)} chapters")

    chapters = []
    previous_summary = None

    for chapter in outline:
        print(f"  Writing chapter {chapter['number']}: {chapter['title']}")
        text = generate_chapter(book, chapter, outline, previous_summary, brand_addendum=brand_addendum)
        summary = summarize_chapter(text, chapter["title"])
        chapters.append({
            "number": chapter["number"],
            "title": chapter["title"],
            "text": text,
            "summary": summary,
        })
        previous_summary = summary
        time.sleep(0.5)

    # Broad scan — one call to find which chapters (if any) need attention
    print("  Broad chapter scan...")
    flagged = broad_verify_chapters(chapters)
    if flagged:
        print(f"  Flagged for deep review: chapters {flagged}")
        for ch_num in flagged:
            ch = next((c for c in chapters if c["number"] == ch_num), None)
            if not ch:
                continue
            review = deep_verify_chapter(ch["text"], ch["title"])
            if not review["passed"]:
                print(f"    Ch{ch_num} issues found — fixing...")
                ch["text"] = fix_chapter(ch["text"], review["issues"], ch["title"])
    else:
        print("  All chapters look good — skipping deep review")

    # Cross-manuscript check (consistency, repetition, tone, gaps)
    print("  Cross-manuscript check...")
    issues = verify_manuscript(book, chapters, output_dir)
    if issues:
        print(f"  Fixing {len(issues)} cross-chapter issue(s)...")
        for issue in issues:
            chapters = fix_manuscript_issue(chapters, issue)

    # Capture voice card for brand consistency
    print("  Capturing voice card...")
    voice_card = capture_voice_card(book, chapters)
    (output_dir / "brand_card.txt").write_text(f"[VOICE]\n{voice_card}")

    # Printable brief — ties book content to daily practice
    print("  Generating printable brief...")
    brief = generate_printable_brief(book, chapters, outline)
    (output_dir / "printable_brief.txt").write_text(brief)
    print(f"  Printable brief saved")

    # Assemble full manuscript
    manuscript_parts = [f"# {book['title']}\n\n*{book['subtitle']}*\n\n---\n"]
    for ch in chapters:
        # Strip any leading title line the LLM may have written to avoid duplication
        lines = ch['text'].split('\n')
        while lines and (lines[0].startswith('#') or lines[0].strip() == ''):
            lines.pop(0)
        body = '\n'.join(lines)
        manuscript_parts.append(f"\n# Chapter {ch['number']}: {ch['title']}\n\n{body}\n")

    manuscript_text = "\n".join(manuscript_parts)
    manuscript_path = output_dir / "manuscript.md"
    manuscript_path.write_text(manuscript_text)

    word_count = len(manuscript_text.split())
    print(f"  Manuscript complete: {word_count:,} words")
    return manuscript_path
