"""
MCP tools for finding published practice questions.

Only published papers and published (verified) questions are returned,
using the same student-safe schema as the practice API: never answers,
mark schemes or unverified content.
"""

from sqlalchemy import func, select

from backend.app.database.database import SessionLocal
from backend.app.database.models import Paper, Question, Topic
from backend.app.schemas.practice_session import PracticeQuestion
from mcp_server.tools.validation import check_filter_text, check_range, get_student_id, parse_id

MAX_QUESTIONS = 20


def list_published_papers(access_token: str, subject: str = "Maths") -> list[dict]:
    """List the published papers a student can practise."""
    get_student_id(access_token)
    subject = check_filter_text(subject, "subject") or "Maths"

    with SessionLocal() as db:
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


def get_published_questions(
    access_token: str,
    paper_id: str | None = None,
    topic: str | None = None,
    question_type: str | None = None,
    max_marks: int | None = None,
    limit: int = 10,
) -> list[dict]:
    """
    Find published questions, optionally filtered by paper, topic name,
    question type (e.g. "fractions") or maximum marks.
    """
    get_student_id(access_token)
    topic = check_filter_text(topic, "topic")
    question_type = check_filter_text(question_type, "question_type")
    limit = check_range(limit, "limit", 1, MAX_QUESTIONS)
    if max_marks is not None:
        max_marks = check_range(max_marks, "max_marks", 1, 10)

    query = (
        select(Question)
        .join(Paper, Question.paper_id == Paper.id)
        .where(
            Paper.verification_status == "published",
            Question.verification_status == "published",
        )
    )
    if paper_id is not None:
        query = query.where(Question.paper_id == parse_id(paper_id, "paper_id"))
    if question_type is not None:
        query = query.where(Question.question_type == question_type)
    if max_marks is not None:
        query = query.where(Question.marks <= max_marks)
    if topic is not None:
        query = query.where(Question.topics.any(func.lower(Topic.name) == topic.lower()))

    with SessionLocal() as db:
        questions = db.scalars(
            query.order_by(Paper.year.desc(), Paper.paper_number, Question.order_index).limit(limit)
        ).all()

        return [
            {
                **PracticeQuestion.model_validate(question).model_dump(mode="json"),
                "paper_id": str(question.paper_id),
                "topics": [t.name for t in question.topics],
            }
            for question in questions
        ]
