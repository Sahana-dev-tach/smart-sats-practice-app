"""
Manually inspect question extraction for a real past-paper PDF.

Usage:
    uv run python scripts/inspect_extraction.py
    uv run python scripts/inspect_extraction.py path/to/paper.pdf
    uv run python scripts/inspect_extraction.py path/to/paper.pdf --images out_dir

It prints a summary of each page, then every extracted question with its
marks, confidence and warnings. With --images it also saves a PNG crop of
each question so you can compare the extracted text with the original.

Nothing here is saved to the database.
"""

import argparse
import json
import sys
from pathlib import Path

# Allow "from backend.app..." imports when run from the project root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.services.pdf_extractor import render_page_png  # noqa: E402
from backend.app.services.question_extractor import extract_paper  # noqa: E402

DEFAULT_PDF = "data/uploads/2025_KS2_mathematics_Paper1_arithmetic.pdf"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", nargs="?", default=DEFAULT_PDF)
    parser.add_argument("--images", help="Folder to save question crops into")
    parser.add_argument("--json", help="File to save the full result as JSON")
    args = parser.parse_args()

    # Windows terminals may not support symbols such as "−" or "²".
    sys.stdout.reconfigure(encoding="utf-8")

    result = extract_paper(args.pdf)

    print(f"PDF: {args.pdf}")
    print(f"Pages: {result['page_count']}")
    print(f"Title: {result['metadata']['title']}")
    print(f"Author: {result['metadata']['author']}")
    print(f"Licence detected: {result['licence']}")

    print("\nPAGES")
    for page in result["pages"]:
        print(
            f"  page {page['page_number']:>2}  {page['page_type']:<13}"
            f" words={page['word_count']:<4} drawings={page['drawing_count']:<5}"
            f" rectangles={page['rectangle_count']:<4}"
            f" questions={page['question_numbers']}"
        )

    print(f"\nQUESTIONS ({len(result['questions'])})")
    for question in result["questions"]:
        print(
            f"\nQ{question['question_number']}  page {question['page_number']}"
            f"  marks={question['marks']}  type={question['question_type']}"
            f"  confidence={question['confidence']}"
            f"  show_your_method={question['show_your_method']}"
        )
        for line in question["question_text"].splitlines() or [""]:
            print(f"    | {line}")
        print(f"    bbox={question['bbox']}")
        for warning in question["warnings"]:
            print(f"    ! {warning}")

    total_marks = sum(q["marks"] or 0 for q in result["questions"])
    print(f"\nTotal marks found: {total_marks}")

    print("\nDOCUMENT WARNINGS")
    for warning in result["warnings"] or ["(none)"]:
        print(f"  {warning}")

    if args.images:
        out_dir = Path(args.images)
        out_dir.mkdir(parents=True, exist_ok=True)
        for question in result["questions"]:
            png = render_page_png(
                args.pdf, question["page_number"], clip=question["bbox"]
            )
            (out_dir / f"q{question['question_number']:02d}.png").write_bytes(png)
        print(f"\nSaved question images to {out_dir}")

    if args.json:
        Path(args.json).write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"Saved JSON to {args.json}")


if __name__ == "__main__":
    main()
