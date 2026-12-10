"""
Published papers a student can practise.

Used by the API (GET /papers/published) and by the MCP server's
list_published_papers tool, so both always agree.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.models import Paper


def list_published_papers(db: Session, subject: str = "Maths") -> list[dict]:
    """Published papers, newest first, with the number and marks of their published questions."""
    papers = db.scalars(
        select(Paper)
        .where(Paper.verification_status == "published", Paper.subject == subject)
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
