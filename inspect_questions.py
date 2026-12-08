
import pymupdf

PDF_PATH = "data/uploads/2025_KS2_mathematics_Paper1_arithmetic.pdf"

with pymupdf.open(PDF_PATH) as pdf:

    for page_number, page in enumerate(pdf, start=1):

        if page_number != 4:
            continue

        print(f"\nPAGE {page_number}")
        print(f"Page size: {page.rect}")

        drawings = page.get_drawings()

        print(f"\nTotal drawings: {len(drawings)}")

        for index, drawing in enumerate(drawings):

            rect = drawing["rect"]

            print(
                f"Drawing {index}: "
                f"x0={rect.x0:.1f}, "
                f"y0={rect.y0:.1f}, "
                f"x1={rect.x1:.1f}, "
                f"y1={rect.y1:.1f}, "
                f"width={rect.width:.1f}, "
                f"height={rect.height:.1f}, "
                f"items={len(drawing['items'])}"
            )
