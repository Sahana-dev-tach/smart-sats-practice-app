"""
Extract candidate questions from a past-paper PDF.

The extractor is deterministic: it only uses PyMuPDF text spans, their
coordinates and fonts, and the vector drawings on each page. It never
guesses what a symbol means. When something cannot be read reliably it is
shown as "[?]" and the question is flagged so an administrator can check it
against the original PDF page.

Every extracted question starts as "pending_review". The original PDF stays
the source of truth.

How a question is found
-----------------------
1. Question numbers: a span containing only 1-2 digits, in the left margin
   of the page, that is visually emphasised (bold or a different colour
   from the body text).
2. Each question owns the vertical strip of the page from its number down
   to the next question number (sorted by position, not by the order the
   text appears in the PDF file).
3. Marks: a "1 mark" / "2 marks" label belongs to the closest question
   number above it on the same page.
4. Question text is rebuilt row by row from the spans in the strip, using
   the drawings for missing-number boxes, fraction bars and long-division
   brackets.
"""

import re
import string
from collections import Counter
from pathlib import Path

import pymupdf


class PdfExtractionError(Exception):
    """Raised when a PDF cannot be opened or read."""


# --- Page layout tolerances -------------------------------------------------
# Ratios are used where possible so that the rules work for any page size.

# Text in the top 6% / bottom 8% of a page is header or footer content
# (download notices, page numbers, barcodes).
HEADER_MARGIN_RATIO = 0.06
FOOTER_MARGIN_RATIO = 0.08

# Question numbers are printed in the left fifth of the page.
QUESTION_NUMBER_MAX_X_RATIO = 0.20

# Fraction numerators can sit slightly above the question number, so each
# question strip starts this many points above its number.
REGION_TOP_PADDING = 20

# Padding added around the final bounding box shown to administrators.
BBOX_PADDING = 6

# Spans smaller than 90% of the main font size are fraction parts or powers.
SMALL_TEXT_RATIO = 0.9

# Size limits (in points) for a drawn rectangle to count as an answer box.
BOX_MIN_WIDTH = 20
BOX_MAX_WIDTH = 300
BOX_MIN_HEIGHT = 15
BOX_MAX_HEIGHT = 80

# Drawings whose colour components are all above this value are light
# grid lines, not boxes or brackets.
LIGHT_COLOUR_THRESHOLD = 0.6

# --- Text patterns ---------------------------------------------------------

QUESTION_NUMBER_PATTERN = re.compile(r"^\d{1,2}$")
MARKS_PATTERN = re.compile(r"^(\d+)\s*marks?$", re.IGNORECASE)
BOLD_FONT_PATTERN = re.compile(r"bold|black|heavy|-hv|-bd", re.IGNORECASE)
BLANK_PAGE_PATTERN = re.compile(r"\[(BLANK PAGE|END OF TEST)\]", re.IGNORECASE)
SHOW_METHOD_PATTERN = re.compile(r"show\s+your\s+method", re.IGNORECASE)

# Footer/header text that is never part of a question.
IGNORED_TEXT_PATTERNS = [
    re.compile(r"^Downloaded from", re.IGNORECASE),
    re.compile(r"^Please do not write on this page", re.IGNORECASE),
]

OGL_PATTERN = re.compile(r"Open Government Licence\s*v?3\.0", re.IGNORECASE)

# Characters we trust in question text. Anything else (for example "{"
# coming from a symbol font) is replaced with "[?]" for human review.
KNOWN_CHARACTERS = set(
    string.ascii_letters + string.digits + " .,;:%()+-−×÷=/<>£$?!'’\""
)
UNKNOWN_SYMBOL = "[?]"
MISSING_NUMBER_BOX = "[ ]"

OPERATORS = {
    "+": "addition",
    "−": "subtraction",
    "-": "subtraction",
    "×": "multiplication",
    "÷": "division",
}

SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

CONFIDENCE_ORDER = {"low": 0, "medium": 1, "high": 2}


def _lower_confidence(current: str, new: str) -> str:
    """Return whichever of the two confidence levels is lower."""
    if CONFIDENCE_ORDER[new] < CONFIDENCE_ORDER[current]:
        return new
    return current


def _is_light(colour: tuple | None) -> bool:
    return colour is None or all(
        component > LIGHT_COLOUR_THRESHOLD for component in colour
    )


def open_pdf(file_path: str) -> pymupdf.Document:
    """Open a PDF, raising PdfExtractionError if it cannot be read."""
    pdf_path = Path(file_path)

    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {file_path}")

    # Open from bytes rather than the path, so a failed open never leaves
    # the file locked (on Windows a locked file cannot be deleted).
    try:
        pdf = pymupdf.open(stream=pdf_path.read_bytes(), filetype="pdf")
    except Exception as exc:
        raise PdfExtractionError(
            "The file could not be opened as a PDF."
        ) from exc

    if pdf.needs_pass:
        pdf.close()
        raise PdfExtractionError("The PDF is password protected.")

    if pdf.page_count == 0:
        pdf.close()
        raise PdfExtractionError("The PDF has no pages.")

    return pdf


def _get_spans(page: pymupdf.Page) -> list[dict]:
    """Return the text spans of a page, without header and footer text."""
    top_limit = page.rect.height * HEADER_MARGIN_RATIO
    bottom_limit = page.rect.height * (1 - FOOTER_MARGIN_RATIO)

    spans = []

    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                text = span["text"]
                bbox = pymupdf.Rect(span["bbox"])

                if not text.strip():
                    continue

                if bbox.y1 < top_limit or bbox.y0 > bottom_limit:
                    continue

                if any(
                    pattern.search(text.strip())
                    for pattern in IGNORED_TEXT_PATTERNS
                ):
                    continue

                spans.append(
                    {
                        "text": text,
                        "bbox": bbox,
                        "size": span["size"],
                        "font": span["font"],
                        "color": span["color"],
                        # PyMuPDF flag 16 means bold; some fonts only
                        # show boldness in their name (e.g. "...-Hv").
                        "is_bold": bool(span["flags"] & 16)
                        or bool(BOLD_FONT_PATTERN.search(span["font"])),
                    }
                )

    return spans


def _find_question_labels(spans: list[dict], page_width: float) -> list[dict]:
    """Find question-number spans, sorted from top to bottom."""
    if not spans:
        return []

    # The most common text colour on the page is the body text colour.
    colour_counts = Counter()
    for span in spans:
        colour_counts[span["color"]] += len(span["text"].strip())
    body_colour = colour_counts.most_common(1)[0][0]

    labels = []

    for span in spans:
        text = span["text"].strip()

        if not QUESTION_NUMBER_PATTERN.fullmatch(text):
            continue

        if span["bbox"].x0 > page_width * QUESTION_NUMBER_MAX_X_RATIO:
            continue

        # Plain digits in the margin (e.g. part of a column calculation)
        # are not question numbers; question numbers stand out.
        if not span["is_bold"] and span["color"] == body_colour:
            continue

        labels.append({"question_number": int(text), "span": span})

    return sorted(labels, key=lambda label: label["span"]["bbox"].y0)


def _get_page_drawings(page: pymupdf.Page) -> tuple[list, list, list]:
    """
    Split the vector drawings of a page into boxes, vertical lines and
    horizontal lines. Light-coloured grid lines are ignored.
    """
    boxes = []
    vertical_lines = []
    horizontal_lines = []

    for drawing in page.get_drawings():
        stroke_colour = drawing.get("color")

        if "s" not in drawing["type"] or _is_light(stroke_colour):
            continue

        for item in drawing["items"]:
            if item[0] == "re":
                rect = pymupdf.Rect(item[1])
                if (
                    BOX_MIN_WIDTH <= rect.width <= BOX_MAX_WIDTH
                    and BOX_MIN_HEIGHT <= rect.height <= BOX_MAX_HEIGHT
                ):
                    boxes.append(rect)

            elif item[0] == "l":
                start, end = item[1], item[2]
                if abs(start.x - end.x) < 1:
                    vertical_lines.append(
                        pymupdf.Rect(start.x, min(start.y, end.y),
                                     start.x, max(start.y, end.y))
                    )
                elif abs(start.y - end.y) < 1:
                    horizontal_lines.append(
                        pymupdf.Rect(min(start.x, end.x), start.y,
                                     max(start.x, end.x), start.y)
                    )

    return boxes, vertical_lines, horizontal_lines


def _pair_fractions(
    small_spans: list[dict],
    horizontal_lines: list,
) -> tuple[list[dict], list[dict], list[str]]:
    """
    Pair small spans that are stacked on top of each other into fractions.

    Returns (fractions, leftover small spans, warnings).
    """
    fractions = []
    warnings = []
    used = set()
    ordered = sorted(small_spans, key=lambda span: span["bbox"].y0)

    for top_index, top in enumerate(ordered):
        if top_index in used:
            continue

        for bottom_index, bottom in enumerate(ordered):
            if bottom_index in used or bottom_index == top_index:
                continue

            top_box, bottom_box = top["bbox"], bottom["bbox"]

            # The two numbers must overlap horizontally...
            overlap = min(top_box.x1, bottom_box.x1) - max(top_box.x0, bottom_box.x0)
            narrower = min(top_box.width, bottom_box.width)
            # ...and the bottom one must start just below the top one.
            is_below = top_box.y0 < bottom_box.y0 and (
                bottom_box.y0 - top_box.y1 < top_box.height
            )

            if overlap < narrower * 0.3 or not is_below:
                continue

            fraction_box = top_box | bottom_box
            has_bar = any(
                fraction_box.y0 < line.y0 < fraction_box.y1
                and line.x0 < fraction_box.x1
                and line.x1 > fraction_box.x0
                for line in horizontal_lines
            )

            if not has_bar:
                warnings.append(
                    "Stacked numbers without a fraction bar were read as a "
                    "fraction; check the original page."
                )

            fractions.append(
                {
                    "kind": "fraction",
                    "text": f"{top['text'].strip()}/{bottom['text'].strip()}",
                    "bbox": fraction_box,
                }
            )
            used.update({top_index, bottom_index})
            break

    leftovers = [
        span for index, span in enumerate(ordered) if index not in used
    ]

    return fractions, leftovers, warnings


def _group_into_rows(items: list[dict], tolerance: float) -> list[dict]:
    """Group items whose vertical centres are close into rows."""
    rows = []

    for item in sorted(items, key=lambda item: item["bbox"].y0):
        centre = (item["bbox"].y0 + item["bbox"].y1) / 2

        for row in rows:
            if abs(row["centre"] - centre) <= tolerance:
                row["items"].append(item)
                row["bbox"] = row["bbox"] | item["bbox"]
                break
        else:
            rows.append(
                {"items": [item], "bbox": pymupdf.Rect(item["bbox"]), "centre": centre}
            )

    return rows


def _closest_row(rows: list[dict], bbox: pymupdf.Rect) -> dict:
    centre = (bbox.y0 + bbox.y1) / 2
    return min(rows, key=lambda row: abs(row["centre"] - centre))


def _find_division_bracket(
    row_items: list[dict],
    vertical_lines: list,
    horizontal_lines: list,
) -> float | None:
    """
    Look for a long-division bracket drawn between the digits of a row:
    a dark vertical line with a dark horizontal line running right from
    its top. Returns the x position of the bracket, or None.
    """
    row_box = row_items[0]["bbox"]
    for item in row_items:
        row_box = row_box | item["bbox"]

    for vertical in vertical_lines:
        overlaps_row = vertical.y0 < row_box.y1 and vertical.y1 > row_box.y0
        inside_row = row_items[0]["bbox"].x1 <= vertical.x0 <= row_items[-1]["bbox"].x0

        if not (overlaps_row and inside_row):
            continue

        has_top_line = any(
            abs(line.y0 - vertical.y0) < 3
            and abs(line.x0 - vertical.x0) < 3
            and line.x1 > vertical.x0
            for line in horizontal_lines
        )

        if has_top_line:
            return vertical.x0

    return None


def _join_row(items: list[dict], main_size: float, is_column_row: bool) -> str:
    """Join the items of one row (sorted left to right) into text."""
    text = ""
    previous = None

    for item in items:
        if previous is not None:
            if item["kind"] == "superscript":
                separator = ""
            elif is_column_row:
                # Column calculations put one digit per grid square.
                both_digits = previous["text"].isdigit() and item["text"].isdigit()
                separator = "" if both_digits else " "
            elif item["kind"] in ("fraction", "box") or previous["kind"] in ("fraction", "box"):
                separator = " "
            else:
                gap = item["bbox"].x0 - previous["bbox"].x1
                separator = " " if gap > main_size * 0.25 else ""
            text += separator

        text += item["text"]
        previous = item

    return " ".join(text.split())


def _build_question_text(
    spans: list[dict],
    boxes: list,
    vertical_lines: list,
    horizontal_lines: list,
) -> dict:
    """
    Rebuild question text from the spans and drawings inside one question.

    Returns a dict with text, warnings, confidence, features and the
    number of separate answer boxes.
    """
    warnings = []
    features = set()
    confidence = "high"

    if not spans:
        return {
            "text": "",
            "warnings": ["No question text was found."],
            "confidence": "low",
            "features": features,
            "answer_box_count": len(boxes),
        }

    main_size = max(span["size"] for span in spans)
    normal_spans = [s for s in spans if s["size"] >= main_size * SMALL_TEXT_RATIO]
    small_spans = [s for s in spans if s["size"] < main_size * SMALL_TEXT_RATIO]

    # Replace characters we cannot trust (e.g. symbols from special fonts).
    items = []
    unknown_fonts = set()
    for span in normal_spans:
        safe_text = ""
        for character in span["text"]:
            if character in KNOWN_CHARACTERS:
                safe_text += character
            else:
                safe_text += f" {UNKNOWN_SYMBOL} "
                unknown_fonts.add(span["font"])
        items.append({"kind": "text", "text": safe_text, "bbox": span["bbox"]})

    if unknown_fonts:
        features.add("unknown_symbol")
        confidence = "low"
        warnings.append(
            "Unrecognised symbol(s) shown as [?] (font: "
            + ", ".join(sorted(unknown_fonts))
            + "). Read the symbol from the original page."
        )

    rows = _group_into_rows(items, tolerance=main_size * 0.5)

    # Fractions and powers are attached to the nearest row.
    fractions, leftovers, fraction_warnings = _pair_fractions(
        small_spans, horizontal_lines
    )
    if fractions:
        features.add("fraction")
        confidence = _lower_confidence(confidence, "medium")
        warnings.append("Fractions were rebuilt from stacked numbers.")
    if fraction_warnings:
        confidence = "low"
        warnings.extend(fraction_warnings)

    for fraction in fractions:
        if not rows:
            rows = _group_into_rows([fraction], tolerance=main_size * 0.5)
        else:
            _closest_row(rows, fraction["bbox"])["items"].append(fraction)

    for span in leftovers:
        item = {"kind": "text", "text": span["text"].strip(), "bbox": span["bbox"]}
        if not rows:
            rows = _group_into_rows([item], tolerance=main_size * 0.5)
            continue

        row = _closest_row(rows, span["bbox"])
        span_centre = (span["bbox"].y0 + span["bbox"].y1) / 2
        # A small number raised above the line is a power, e.g. 5².
        if span_centre < row["centre"] - row["bbox"].height * 0.15:
            item["kind"] = "superscript"
            item["text"] = item["text"].translate(SUPERSCRIPT_DIGITS)
            features.add("superscript")
            confidence = _lower_confidence(confidence, "medium")
            warnings.append("A raised number was read as a power (e.g. 5²).")
        row["items"].append(item)

    # Boxes on the same line as the text are missing-number boxes; the
    # others are answer boxes for writing the final answer.
    answer_box_count = 0
    for box in boxes:
        inline_row = None
        for row in rows:
            overlap = min(box.y1, row["bbox"].y1) - max(box.y0, row["bbox"].y0)
            if overlap > row["bbox"].height * 0.5:
                inline_row = row
                break

        if inline_row is None:
            answer_box_count += 1
        else:
            inline_row["items"].append(
                {"kind": "box", "text": MISSING_NUMBER_BOX, "bbox": box}
            )
            features.add("missing_box")
            confidence = _lower_confidence(confidence, "medium")
            warnings.append("A missing-number box is shown as [ ].")

    # Build the text of each row, top to bottom.
    lines = []
    for row in sorted(rows, key=lambda row: row["centre"]):
        row_items = sorted(row["items"], key=lambda item: item["bbox"].x0)

        # Column calculations (long multiplication/division) are written
        # one character per grid square.
        is_column_row = len(row_items) >= 2 and all(
            item["kind"] == "text" and len(item["text"].strip()) == 1
            for item in row_items
        )

        bracket_x = None
        if is_column_row:
            features.add("column_layout")
            confidence = _lower_confidence(confidence, "medium")
            bracket_x = _find_division_bracket(
                row_items, vertical_lines, horizontal_lines
            )

        if bracket_x is not None:
            divisor = _join_row(
                [i for i in row_items if i["bbox"].x1 <= bracket_x], main_size, True
            )
            dividend = _join_row(
                [i for i in row_items if i["bbox"].x0 >= bracket_x], main_size, True
            )
            if divisor.isdigit() and dividend.isdigit():
                features.add("long_division")
                warnings.append(
                    "Long division layout was rebuilt from a drawn bracket "
                    f"as '{dividend} ÷ {divisor}'."
                )
                lines.append(f"{dividend} ÷ {divisor}")
                continue
            confidence = "low"
            warnings.append("A division bracket was found but could not be read.")

        line_text = _join_row(row_items, main_size, is_column_row)
        if not line_text:
            continue

        # A line starting with an operator continues the line above,
        # e.g. "614" above "× 32" in long multiplication.
        if lines and line_text[0] in OPERATORS:
            lines[-1] = f"{lines[-1]} {line_text}"
            if is_column_row:
                warnings.append(
                    f"Vertical layout was rebuilt as '{lines[-1]}'."
                )
        else:
            lines.append(line_text)

    text = "\n".join(lines)

    if not text:
        confidence = "low"
        warnings.append("No question text was found.")

    return {
        "text": text,
        "warnings": warnings,
        "confidence": confidence,
        "features": features,
        "answer_box_count": answer_box_count,
    }


def _classify_question_type(text: str, features: set) -> str | None:
    """Give a best-effort question type. Admins can correct it."""
    if "long_division" in features:
        return "long_division"
    if "column_layout" in features and "×" in text:
        return "long_multiplication"
    if "missing_box" in features:
        return "missing_number"
    if "%" in text:
        return "percentages"
    if "fraction" in features:
        return "fractions"
    if "superscript" in features or "(" in text:
        return "order_of_operations"
    if re.search(r"\d\.\d", text):
        return "decimals"

    operator_types = {name for symbol, name in OPERATORS.items() if symbol in text}
    if len(operator_types) == 1:
        return operator_types.pop()
    if len(operator_types) > 1:
        return "mixed_operations"
    return None


def _extract_page_questions(
    page: pymupdf.Page,
    page_number: int,
    spans: list[dict],
    labels: list[dict],
) -> tuple[list[dict], list[str]]:
    """Extract every question on one page. Returns (questions, warnings)."""
    page_warnings = []
    bottom_limit = page.rect.height * (1 - FOOTER_MARGIN_RATIO)

    boxes, vertical_lines, horizontal_lines = _get_page_drawings(page)

    marks_labels = [
        span for span in spans if MARKS_PATTERN.fullmatch(span["text"].strip())
    ]

    # The small "marker's box" sits in the marks column at the side of the
    # page. Boxes in that column are not answer or missing-number boxes.
    if marks_labels:
        marks_column_x = min(span["bbox"].x0 for span in marks_labels) - 10
        boxes = [box for box in boxes if box.x0 < marks_column_x]

    # Each marks label belongs to the closest question number above it.
    marks_by_label = {index: [] for index in range(len(labels))}
    for marks_span in marks_labels:
        owner_index = None
        for index, label in enumerate(labels):
            if label["span"]["bbox"].y0 <= marks_span["bbox"].y0:
                owner_index = index
        if owner_index is None:
            page_warnings.append(
                f"Page {page_number}: marks label '{marks_span['text'].strip()}' "
                "is not below any question number."
            )
        else:
            marks_by_label[owner_index].append(marks_span)

    questions = []

    for index, label in enumerate(labels):
        label_box = label["span"]["bbox"]
        top = max(0, label_box.y0 - REGION_TOP_PADDING)
        if index + 1 < len(labels):
            bottom = labels[index + 1]["span"]["bbox"].y0 - REGION_TOP_PADDING
        else:
            bottom = bottom_limit
        region = pymupdf.Rect(0, top, page.rect.width, bottom)

        own_marks = marks_by_label[index]
        warnings = []
        confidence = "high"

        # Collect the spans in this question's strip.
        content_spans = []
        label_column_text = []
        for span in spans:
            centre_y = (span["bbox"].y0 + span["bbox"].y1) / 2
            if not (region.y0 <= centre_y <= region.y1):
                continue
            if span is label["span"] or span in own_marks:
                continue
            if MARKS_PATTERN.fullmatch(span["text"].strip()):
                continue
            # Text under the question number (e.g. "Show your method") is
            # an instruction, not part of the calculation.
            if span["bbox"].x0 < label_box.x1:
                label_column_text.append(span["text"].strip())
                continue
            content_spans.append(span)

        side_text = " ".join(label_column_text)
        show_your_method = bool(SHOW_METHOD_PATTERN.search(side_text))
        if side_text and not show_your_method:
            warnings.append(f"Text beside the question number was ignored: '{side_text}'.")
            confidence = "medium"

        question_boxes = [box for box in boxes if region.contains(box)]
        built = _build_question_text(
            content_spans, question_boxes, vertical_lines, horizontal_lines
        )
        warnings.extend(built["warnings"])
        confidence = _lower_confidence(confidence, built["confidence"])

        # Marks
        marks = None
        if len(own_marks) == 1:
            marks = int(MARKS_PATTERN.fullmatch(own_marks[0]["text"].strip()).group(1))
        elif not own_marks:
            warnings.append("No marks label was found for this question.")
            confidence = "low"
        else:
            warnings.append("More than one marks label was found; enter the marks manually.")
            confidence = "low"

        # Tight bounding box around everything that belongs to the question,
        # used to show the administrator the right part of the page.
        bbox = pymupdf.Rect(label_box)
        for part in content_spans + own_marks:
            bbox |= part["bbox"]
        for box in question_boxes:
            bbox |= box
        bbox = (bbox + (-BBOX_PADDING, -BBOX_PADDING, BBOX_PADDING, BBOX_PADDING)) & page.rect

        words = [
            {"text": word[4], "bbox": [round(value, 2) for value in word[:4]]}
            for word in page.get_text("words", clip=region)
            if pymupdf.Rect(word[:4]) != label_box
        ]

        questions.append(
            {
                "question_number": label["question_number"],
                "page_number": page_number,
                "question_text": built["text"],
                "marks": marks,
                "question_type": _classify_question_type(
                    built["text"], built["features"]
                ),
                "show_your_method": show_your_method,
                "bbox": [round(value, 2) for value in bbox],
                "answer_box_count": built["answer_box_count"],
                "confidence": confidence,
                "warnings": warnings,
                "text_items": words,
                "verification_status": "pending_review",
            }
        )

    return questions, page_warnings


def extract_paper(file_path: str) -> dict:
    """
    Inspect every page of a PDF and extract candidate questions.

    Returns a dict with:
      page_count, metadata, licence, pages (inspection summary for each
      page), questions (sorted by question number) and warnings
      (document-level problems such as missing question numbers).
    """
    pages = []
    questions = []
    warnings = []
    all_text = []

    pdf = open_pdf(file_path)

    with pdf:
        metadata = {
            "title": pdf.metadata.get("title") or None,
            "author": pdf.metadata.get("author") or None,
        }

        for page_number, page in enumerate(pdf, start=1):
            spans = _get_spans(page)
            labels = _find_question_labels(spans, page.rect.width)
            page_text = " ".join(span["text"].strip() for span in spans)
            all_text.append(page.get_text())

            if labels:
                page_type = "questions"
            elif not page_text or BLANK_PAGE_PATTERN.search(page_text):
                page_type = "blank"
            else:
                # Cover, instructions or back page.
                page_type = "non_question"

            drawings = page.get_drawings()
            pages.append(
                {
                    "page_number": page_number,
                    "width": round(page.rect.width, 2),
                    "height": round(page.rect.height, 2),
                    "page_type": page_type,
                    "text_block_count": len(page.get_text("blocks")),
                    "word_count": len(page.get_text("words")),
                    "span_count": len(spans),
                    "fonts": sorted({span["font"] for span in spans}),
                    "drawing_count": len(drawings),
                    "rectangle_count": sum(
                        1 for d in drawings for item in d["items"] if item[0] == "re"
                    ),
                    "image_count": len(page.get_images(full=True)),
                    "question_numbers": [label["question_number"] for label in labels],
                }
            )

            if labels:
                page_questions, page_warnings = _extract_page_questions(
                    page, page_number, spans, labels
                )
                questions.extend(page_questions)
                warnings.extend(page_warnings)

    questions.sort(key=lambda question: (question["question_number"], question["page_number"]))

    # Check the numbering is complete and unique.
    numbers = [question["question_number"] for question in questions]
    if not numbers:
        warnings.append("No questions were found in this PDF.")
    else:
        duplicates = sorted({n for n in numbers if numbers.count(n) > 1})
        missing = sorted(set(range(1, max(numbers) + 1)) - set(numbers))
        if duplicates:
            warnings.append(f"Duplicate question numbers found: {duplicates}.")
        if missing:
            warnings.append(f"Question numbers missing from the sequence: {missing}.")

    licence = None
    if OGL_PATTERN.search(" ".join(all_text)):
        licence = "Open Government Licence v3.0"

    return {
        "page_count": len(pages),
        "metadata": metadata,
        "licence": licence,
        "pages": pages,
        "questions": questions,
        "warnings": warnings,
    }


def inspect_pdf(file_path: str) -> list[dict]:
    """Return the page-by-page inspection summary of a PDF."""
    return extract_paper(file_path)["pages"]


def extract_questions_from_pdf(file_path: str) -> list[dict]:
    """Return the candidate questions of a PDF, sorted by number."""
    return extract_paper(file_path)["questions"]
