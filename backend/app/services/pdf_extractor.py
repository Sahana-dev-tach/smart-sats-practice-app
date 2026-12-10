import pymupdf


def extract_text_from_pdf(file_path: str) -> list[dict]:
    """
    Extract text from a PDF, page by page.
    Identify pages that may need OCR or image review.
    """

    extracted_pages = []

    with pymupdf.open(file_path) as pdf:

        for page_number, page in enumerate(pdf, start=1):

            page_text = page.get_text("text").strip()

            image_count = len(page.get_images(full=True))

            status = "text_extracted" if page_text else "needs_ocr"

            extracted_pages.append(
                {
                    "page_number": page_number,
                    "text": page_text,
                    "image_count": image_count,
                    "has_images": image_count > 0,
                    "status": status,
                }
            )

    return extracted_pages


def render_page_png(
    file_path: str,
    page_number: int,
    clip: list[float] | None = None,
    zoom: float = 2.0,
) -> bytes:
    """
    Render one page of the original PDF as a PNG image.

    Pages are rendered on demand from the stored PDF, so no images need to
    be saved in the database. Pass clip=[x0, y0, x1, y1] to render only
    part of the page, e.g. a single question.
    """
    with pymupdf.open(file_path) as pdf:
        if page_number < 1 or page_number > pdf.page_count:
            raise ValueError(
                f"Page {page_number} does not exist; the PDF has "
                f"{pdf.page_count} pages."
            )

        page = pdf[page_number - 1]
        clip_rect = pymupdf.Rect(clip) if clip else None
        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(zoom, zoom),
            clip=clip_rect,
        )
        return pixmap.tobytes("png")

def count_pdf_pages(file_path: str) -> int | None:
    """The number of pages in the PDF, or None if it is missing or unreadable."""
    try:
        with pymupdf.open(file_path) as pdf:
            return pdf.page_count
    except Exception:
        return None
