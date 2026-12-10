
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.database import get_db
from backend.app.database.models.paper import Paper
from backend.app.database.models.question import QUESTION_STATUSES, Question
from backend.app.schemas.question import (
    MarkSchemeImport,
    PaperReviewStatus,
    QuestionCreate,
    QuestionResponse,
)
from backend.app.schemas.paper import PublishedPaper
from backend.app.services import papers, question_review
from backend.app.services.pdf_extractor import extract_text_from_pdf, render_page_png
from backend.app.services.question_extractor import PdfExtractionError, extract_paper
from backend.app.services.question_review import (
    ReviewError,
    build_questions_from_extraction,
)

router = APIRouter(prefix="/papers", tags=["Papers"])

UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

OGL_LICENCE = "Open Government Licence v3.0"
OGL_ATTRIBUTION = (
    "Contains public sector information licensed under the "
    "Open Government Licence v3.0."
)


def _get_paper_or_404(db: Session, paper_id: uuid.UUID) -> Paper:
    paper = db.get(Paper, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    return paper


@router.get("/published", response_model=list[PublishedPaper])
def list_published_papers(db: Session = Depends(get_db)):
    """Papers students can practise, newest first. No questions or answers."""
    return papers.list_published_papers(db)


@router.post("/upload")
async def upload_paper(
    title: str = Form(...),
    subject: str = Form(...),
    year: int = Form(...),
    paper_number: int = Form(...),
    file: UploadFile = File(...),
    source_name: str | None = Form(None),
    source_url: str | None = Form(None),
    licence: str | None = Form(None),
    attribution: str | None = Form(None),
    db: Session = Depends(get_db),
):
    """
    Upload a past paper, extract its text and candidate questions, and save
    them. Every extracted question is saved as "pending_review" and must be
    checked by an administrator before it can be published.
    """

    # Validate paper metadata
    if not title.strip():
        raise HTTPException(status_code=400, detail="Paper title is required.")

    if not subject.strip():
        raise HTTPException(status_code=400, detail="Subject is required.")

    if year < 1 or paper_number < 1:
        raise HTTPException(
            status_code=400,
            detail="Year and paper number must be positive integers.",
        )

    # Validate file extension
    if not file.filename or Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed.",
        )

    file_id = uuid.uuid4()
    file_path = UPLOAD_DIR / f"{file_id}.pdf"

    try:
        # Read at most 10 MB + 1 byte
        file_content = await file.read(MAX_FILE_SIZE + 1)

        if not file_content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded PDF is empty.",
            )

        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="PDF file size must not exceed 10 MB.",
            )

        # Basic PDF signature validation
        if not file_content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is not a valid PDF.",
            )

        # Save PDF to disk. The original file is the source of truth and is
        # used later to show administrators each page.
        file_path.write_bytes(file_content)

        # Find candidate questions (also checks the PDF can be read)
        extraction = extract_paper(str(file_path))

        # Extract text from each page
        extracted_pages = extract_text_from_pdf(str(file_path))

        # Source attribution: use the values given, otherwise what the
        # PDF itself says about its author and licence.
        paper_licence = (licence or "").strip() or extraction["licence"]
        paper_attribution = (attribution or "").strip() or None
        if paper_attribution is None and paper_licence == OGL_LICENCE:
            paper_attribution = OGL_ATTRIBUTION

        # Create Paper database record
        paper = Paper(
            title=title.strip(),
            subject=subject.strip(),
            year=year,
            paper_number=paper_number,
            file_path=str(file_path),
            source_name=(source_name or "").strip(
            ) or extraction["metadata"]["author"],
            source_url=(source_url or "").strip() or None,
            licence=paper_licence,
            attribution=paper_attribution,
            verification_status="pending_review",
        )
        paper.questions = build_questions_from_extraction(
            extraction["questions"])

        db.add(paper)
        db.commit()
        db.refresh(paper)

        return {
            "message": "PDF uploaded successfully.",
            "paper_id": str(paper.id),
            "title": paper.title,
            "subject": paper.subject,
            "year": paper.year,
            "paper_number": paper.paper_number,
            "verification_status": paper.verification_status,
            "filename": file.filename,
            "total_pages": len(extracted_pages),
            "pages": extracted_pages,
            "licence": paper.licence,
            "attribution": paper.attribution,
            "page_types": [
                {"page_number": page["page_number"],
                    "page_type": page["page_type"]}
                for page in extraction["pages"]
            ],
            "questions_extracted": len(paper.questions),
            "questions_needing_attention": sum(
                1 for q in paper.questions if q.extraction_confidence == "low"
            ),
            "extraction_warnings": extraction["warnings"],
            "questions": [
                {
                    "id": str(question.id),
                    "question_number": question.question_number,
                    "page_number": question.page_number,
                    "question_text": question.question_text,
                    "marks": question.marks,
                    "question_type": question.question_type,
                    "extraction_confidence": question.extraction_confidence,
                    "verification_status": question.verification_status,
                }
                for question in sorted(paper.questions, key=lambda q: q.order_index)
            ],
        }

    except HTTPException:
        raise

    except PdfExtractionError as exc:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    except Exception as exc:
        db.rollback()

        # Remove the saved PDF if processing or database saving fails
        file_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail="Unable to process or save the uploaded PDF.",
        ) from exc

    finally:
        await file.close()


@router.get("/{paper_id}/questions", response_model=list[QuestionResponse])
def list_paper_questions(
    paper_id: uuid.UUID,
    status: str | None = None,
    db: Session = Depends(get_db),
):
    """
    List a paper's questions in order. Use ?status=published to get only
    the questions that students may practise.
    """
    _get_paper_or_404(db, paper_id)

    if status is not None and status not in QUESTION_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"status must be one of: {', '.join(QUESTION_STATUSES)}.",
        )

    query = select(Question).where(Question.paper_id == paper_id)
    if status is not None:
        query = query.where(Question.verification_status == status)

    return db.scalars(query.order_by(Question.order_index)).all()


@router.post("/{paper_id}/questions", response_model=QuestionResponse, status_code=201)
def add_question(
    paper_id: uuid.UUID,
    new_question: QuestionCreate,
    db: Session = Depends(get_db),
):
    """Add a question the extractor missed. It still needs verifying."""
    paper = _get_paper_or_404(db, paper_id)

    try:
        question = question_review.add_question(
            paper,
            new_question.question_number,
            new_question.question_text,
            new_question.marks,
            new_question.page_number,
            new_question.question_type,
        )
    except ReviewError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    db.refresh(question)
    return question


@router.put("/{paper_id}/mark-schemes")
def import_mark_schemes(
    paper_id: uuid.UUID,
    mark_scheme_import: MarkSchemeImport,
    db: Session = Depends(get_db),
):
    """
    Import the answer key for many questions at once (typed up from the
    official mark scheme). Each answer key must still be verified.
    """
    paper = _get_paper_or_404(db, paper_id)

    try:
        imported = question_review.import_mark_schemes(
            paper,
            [entry.model_dump() for entry in mark_scheme_import.mark_schemes],
        )
    except ReviewError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    db.commit()
    return {"paper_id": str(paper.id), "mark_schemes_imported": imported}


@router.get("/{paper_id}/review-status", response_model=PaperReviewStatus)
def get_review_status(paper_id: uuid.UUID, db: Session = Depends(get_db)):
    """Show review progress and what still blocks publishing."""
    paper = _get_paper_or_404(db, paper_id)
    blockers = question_review.get_publish_blockers(paper)

    questions_by_status = {status: 0 for status in QUESTION_STATUSES}
    for question in paper.questions:
        questions_by_status[question.verification_status] += 1

    return PaperReviewStatus(
        paper_id=paper.id,
        verification_status=paper.verification_status,
        question_count=len(paper.questions),
        questions_by_status=questions_by_status,
        mark_schemes_verified=sum(
            1
            for q in paper.questions
            if q.mark_scheme is not None
            and q.mark_scheme.verification_status == "verified"
        ),
        can_publish=not blockers,
        blockers=blockers,
    )


@router.post("/{paper_id}/publish")
def publish_paper(paper_id: uuid.UUID, db: Session = Depends(get_db)):
    """
    Publish the paper for student practice. Refused (409) while any
    question or mark scheme is still waiting for verification.
    """
    paper = _get_paper_or_404(db, paper_id)

    try:
        question_review.publish_paper(paper)
    except ReviewError as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "The paper cannot be published yet.",
                "blockers": question_review.get_publish_blockers(paper),
            },
        ) from exc

    db.commit()
    db.refresh(paper)

    return {
        "paper_id": str(paper.id),
        "verification_status": paper.verification_status,
        "questions_published": sum(
            1 for q in paper.questions if q.verification_status == "published"
        ),
    }


@router.get("/{paper_id}/pages/{page_number}/image")
def get_paper_page_image(
    paper_id: uuid.UUID,
    page_number: int,
    db: Session = Depends(get_db),
):
    """Show a page of the original PDF as a PNG, for visual checking."""
    paper = _get_paper_or_404(db, paper_id)

    if not Path(paper.file_path).exists():
        raise HTTPException(
            status_code=404, detail="The original PDF file is missing.")

    try:
        png = render_page_png(paper.file_path, page_number)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return Response(content=png, media_type="image/png")
