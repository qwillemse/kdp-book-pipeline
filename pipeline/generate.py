"""
Content generation pipeline: outline -> chapters -> verification -> manuscript
"""

import anthropic
import json
import os
import re
import time
from pathlib import Path

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

OUTLINE_MODEL = "claude-sonnet-4-6"
CHAPTER_MODEL = "claude-haiku-4-5-20251001"
REVIEW_MODEL = "claude-haiku-4-5-20251001"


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

    response = client.messages.create(
        model=OUTLINE_MODEL,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response.content[0].text.strip()
    # Strip markdown code fences if present
    raw = re.sub(r"^```(?:json)?\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    data = json.loads(raw)
    return data["chapters"]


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


def generate_chapter(book: dict, chapter: dict, outline: list[dict], previous_summary: str | None) -> str:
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
- No filler phrases: "it's important to note", "in conclusion", "as we've seen"
- Vary sentence length. Short punchy sentences mixed with longer ones.
- If you reference tools, techniques, or frameworks, give them real names or invent memorable ones
- End with a natural transition or a concrete action the reader can take now
- Write in markdown (use ## for section headers within the chapter, **bold** for key terms)"""

    response = client.messages.create(
        model=CHAPTER_MODEL,
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}]
    )
    return response.content[0].text.strip()


def verify_chapter(chapter_text: str, chapter_title: str) -> dict:
    """Returns {passed: bool, issues: list[str], cleaned_text: str}"""
    prompt = f"""You are a quality reviewer for a practical how-to book chapter. Review this chapter strictly.

Chapter title: "{chapter_title}"

Check for these problems and list any found:
1. Filler phrases: "it's important to note", "in conclusion", "as mentioned earlier", "it goes without saying", "needless to say", "in this chapter"
2. Repetition: same point made more than once in different words
3. Vague advice with no actionable specifics (e.g. "try to be consistent" with no how)
4. Padding: paragraphs that add length but no value
5. Unnatural LLM patterns: lists of 3 that all start with the same word, over-use of "Additionally," "Furthermore,"

Return JSON only:
{{
  "passed": true/false,
  "issues": ["issue 1", "issue 2"],
  "verdict": "one sentence summary"
}}

Chapter text:
{chapter_text[:4000]}"""

    response = client.messages.create(
        model=REVIEW_MODEL,
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = response.content[0].text.strip()
    raw = re.sub(r"^```(?:json)?\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    result = json.loads(raw)
    result["text"] = chapter_text
    return result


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


def generate_manuscript(book: dict, output_dir: Path) -> Path:
    print(f"Generating outline for: {book['title']}")
    outline = generate_outline(book)

    outline_path = output_dir / "outline.json"
    outline_path.write_text(json.dumps(outline, indent=2))
    print(f"  Outline: {len(outline)} chapters")

    chapters = []
    previous_summary = None

    for chapter in outline:
        print(f"  Writing chapter {chapter['number']}: {chapter['title']}")
        text = generate_chapter(book, chapter, outline, previous_summary)

        # Verify and fix if needed
        review = verify_chapter(text, chapter['title'])
        if not review["passed"]:
            print(f"    Issues found: {review['verdict']} — fixing...")
            text = fix_chapter(text, review["issues"], chapter['title'])

        chapters.append({
            "number": chapter["number"],
            "title": chapter["title"],
            "text": text
        })

        previous_summary = summarize_chapter(text, chapter["title"])
        time.sleep(0.5)  # avoid rate limits

    # Assemble full manuscript
    manuscript_parts = [f"# {book['title']}\n\n*{book['subtitle']}*\n\n---\n"]
    for ch in chapters:
        manuscript_parts.append(f"\n# Chapter {ch['number']}: {ch['title']}\n\n{ch['text']}\n")

    manuscript_text = "\n".join(manuscript_parts)
    manuscript_path = output_dir / "manuscript.md"
    manuscript_path.write_text(manuscript_text)

    word_count = len(manuscript_text.split())
    print(f"  Manuscript complete: {word_count:,} words")
    return manuscript_path
