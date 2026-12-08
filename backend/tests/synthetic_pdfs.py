"""
Helpers that draw small, repeatable test papers with PyMuPDF.

The layout imitates a KS2 arithmetic paper: blue bold question numbers in
the left margin, the calculation to the right, a light working grid, a
blue answer box and a "1 mark" label in a marks column on the right.
Coordinates are PDF points on an A4 page (595 x 842).
"""

import pymupdf

PAGE_WIDTH = 595
PAGE_HEIGHT = 842

BLUE = (0, 0.37, 0.67)
DARK = (0.14, 0.12, 0.13)
LIGHT_GREY = (0.7, 0.7, 0.71)

QUESTION_X = 94
MARKS_X = 505


def new_page(pdf: pymupdf.Document, page_number: int | None = None) -> pymupdf.Page:
    """Add an A4 page with a download header and a page-number footer."""
    page = pdf.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    page.insert_text((215, 34), "Downloaded from www.example.co.uk", fontsize=8)
    if page_number is not None:
        page.insert_text((64, 812), f"Page {page_number} of 20", fontsize=12)
    return page


def add_question_number(page: pymupdf.Page, number: int, baseline: float) -> None:
    page.insert_text((47, baseline), str(number), fontsize=18, fontname="hebo", color=BLUE)


def add_text(page: pymupdf.Page, x: float, baseline: float, text: str,
             size: float = 18, font: str = "helv") -> float:
    """Write text and return the x position where it ends."""
    page.insert_text((x, baseline), text, fontsize=size, fontname=font)
    return x + pymupdf.get_text_length(text, fontname=font, fontsize=size)


def add_marks(page: pymupdf.Page, baseline: float, marks: int) -> None:
    label = "1 mark" if marks == 1 else f"{marks} marks"
    page.insert_text((MARKS_X, baseline), label, fontsize=10)
    # The small marker's box above the label (must not be read as an
    # answer box).
    page.draw_rect(pymupdf.Rect(507, baseline - 45, 535, baseline - 17), color=DARK, width=1)


def add_answer_box(page: pymupdf.Page, bottom: float) -> None:
    page.draw_rect(pymupdf.Rect(400, bottom - 35, 480, bottom), color=BLUE, width=2)


def add_box(page: pymupdf.Page, x: float, baseline: float, width: float = 100) -> float:
    """Draw a missing-number box on the text line; return its right edge."""
    page.draw_rect(pymupdf.Rect(x, baseline - 28, x + width, baseline + 12), color=BLUE, width=2)
    return x + width


def add_fraction(page: pymupdf.Page, x: float, middle: float, numerator: str,
                 denominator: str, with_bar: bool = True) -> float:
    """Draw a stacked fraction centred on `middle`; return its right edge."""
    size = 15
    page.insert_text((x, middle - 3), numerator, fontsize=size)
    page.insert_text((x, middle + 14), denominator, fontsize=size)
    width = max(
        pymupdf.get_text_length(numerator, fontsize=size),
        pymupdf.get_text_length(denominator, fontsize=size),
    )
    if with_bar:
        page.draw_line((x, middle), (x + width, middle), color=DARK, width=1)
    return x + width


def add_grid(page: pymupdf.Page, top: float, bottom: float) -> None:
    """Light grey working grid (should be ignored by the extractor)."""
    x = 80
    while x <= 490:
        page.draw_line((x, top), (x, bottom), color=LIGHT_GREY, width=0.5)
        x += 20
    y = top
    while y <= bottom:
        page.draw_line((80, y), (490, y), color=LIGHT_GREY, width=0.5)
        y += 20


def add_simple_question(page: pymupdf.Page, number: int, top: float, text: str,
                        marks: int = 1) -> None:
    """A one-line question in a slot starting at `top` (about 230pt high)."""
    add_question_number(page, number, top + 20)
    add_text(page, QUESTION_X, top + 17, text)
    add_grid(page, top + 40, top + 200)
    add_answer_box(page, top + 195)
    add_marks(page, top + 200, marks)


def add_column_digits(page: pymupdf.Page, baseline: float, cells: dict[float, str]) -> None:
    """Write one character per grid square, as in long multiplication."""
    for x, character in cells.items():
        page.insert_text((x, baseline), character, fontsize=18)


def add_show_your_method(page: pymupdf.Page, top: float) -> None:
    page.insert_text((38, top), "Show", fontsize=10, fontname="hebo")
    page.insert_text((41, top + 13), "your", fontsize=10, fontname="hebo")
    page.insert_text((34, top + 26), "method", fontsize=10, fontname="hebo")


def add_cover_page(pdf: pymupdf.Document) -> None:
    page = new_page(pdf)
    page.insert_text((90, 250), "Mathematics", fontsize=36, fontname="hebo")
    page.insert_text((90, 300), "Paper 1: arithmetic", fontsize=28)
    page.insert_text((100, 375), "First name", fontsize=12)


def add_blank_page(pdf: pymupdf.Document, page_number: int) -> None:
    page = new_page(pdf, page_number)
    page.insert_text((257, 390), "[BLANK PAGE]", fontsize=12, fontname="hebo")
    page.insert_text((212, 415), "Please do not write on this page.", fontsize=12)


def add_instructions_page(pdf: pymupdf.Document, page_number: int) -> None:
    page = new_page(pdf, page_number)
    page.insert_text((254, 95), "Instructions", fontsize=18, fontname="hebo")
    page.insert_text((84, 210), "You have 30 minutes to complete this test.", fontsize=12)
    # A bold digit inside a sentence must not be read as a question number.
    page.insert_text((84, 620), "You will be awarded", fontsize=12)
    page.insert_text((200, 620), "2", fontsize=12, fontname="hebo")
    page.insert_text((210, 620), "marks for a correct answer.", fontsize=12)


def add_licence_page(pdf: pymupdf.Document, page_number: int) -> None:
    page = new_page(pdf, page_number)
    page.insert_text((42, 640), "© Crown copyright", fontsize=11)
    page.insert_text(
        (42, 660),
        "You may re-use them in accordance with the Open Government Licence v3.0.",
        fontsize=9,
    )


def save(pdf: pymupdf.Document, path) -> str:
    pdf.save(path)
    pdf.close()
    return str(path)
