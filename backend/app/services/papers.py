"""
Papers for students and for administrators.

list_published_papers is used by the API (GET /papers/published) and by the
MCP server's list_published_papers tool, so both always agree.

list_all_papers and get_paper_detail are for the admin screens only: they
include papers that are still being reviewed.
"""

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.app.database.models import Paper, Question
from backend.app.services.pdf_extractor import count_pdf_pages
from backend.app.services.question_review import get_review_progress


def list_published_papers(db: Session, subject: str = "Maths") -> list[dict]:
    """
    Published papers, newest first, with the number and marks of their
    published questions. The subject is matched without regard to capitals
    or surrounding spaces, so a paper uploaded as "maths" is still listed.
    """
    papers = db.scalars(
        select(Paper)
        .where(
            Paper.verification_status == "published",
            func.lower(func.trim(Paper.subject)) == subject.strip().lower(),
        )
        .order_by(Paper.year.desc(), Paper.paper_number)
    ).all()

    result = []
    for paper in papers:
        published = [q for q in paper.questions if q.verification_status == "published"]
        result.append(
            {
                "paper_id": str(paper.id),
                "title": paper.title,
                "subject": paper.subject,
                "year": paper.year,
                "paper_number": paper.paper_number,
                "question_count": len(published),
                "total_marks": sum(q.marks for q in published),
            }
        )
    return result


def _paper_summary(paper: Paper, progress: dict) -> dict:
    return {
        "paper_id": paper.id,
        "title": paper.title,
        "subject": paper.subject,
        "year": paper.year,
        "paper_number": paper.paper_number,
        "verification_status": paper.verification_status,
        "created_at": paper.created_at,
        "question_count": progress["question_count"],
        "questions_by_status": progress["questions_by_status"],
        "mark_schemes_verified": progress["mark_schemes_verified"],
        "can_publish": progress["can_publish"],
        "blocker_count": len(progress["blockers"]),
    }


def list_all_papers(db: Session) -> list[dict]:
    """Every paper, newest upload first, with its review progress."""
    papers = db.scalars(
        select(Paper)
        .options(selectinload(Paper.questions).selectinload(Question.mark_scheme))
        .order_by(Paper.created_at.desc(), Paper.title)
    ).all()
    return [_paper_summary(paper, get_review_progress(paper)) for paper in papers]


def get_paper_detail(paper: Paper) -> dict:
    """One paper with its source details, page count and publishing blockers."""
    progress = get_review_progress(paper)
    page_count = count_pdf_pages(paper.file_path) if Path(paper.file_path).exists() else None
    return {
        **_paper_summary(paper, progress),
        "source_name": paper.source_name,
        "source_url": paper.source_url,
        "licence": paper.licence,
        "attribution": paper.attribution,
        "page_count": page_count,
        "blockers": progress["blockers"],
    }
