"""
Results of a submitted practice session.

Results are built from the marks stored when the exam was submitted
(StudentAnswer.marks_awarded). Nothing is re-marked here, so a result does
not change if a mark scheme is edited later.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.models import Paper, PracticeSession, Question, StudentAnswer
from backend.app.services.marking import METHOD_MARK_NOTE, NO_MARK_SCHEME_NOTE
from backend.app.services.practice_sessions import PracticeSessionError


def build_question_result(question: Question, answer: StudentAnswer) -> dict:
    """The result of one question, as shown to the student."""
    marks_awarded = answer.marks_awarded
    notes = []

    if marks_awarded is None:
        is_correct = None
        notes.append(NO_MARK_SCHEME_NOTE)
    else:
        is_correct = marks_awarded == question.marks
        if not is_correct and question.marks > 1:
            notes.append(METHOD_MARK_NOTE)

    # Only a verified answer key is shown to students.
    mark_scheme = question.mark_scheme
    if mark_scheme is not None and mark_scheme.verification_status == "verified":
        accepted_answers = mark_scheme.accepted_answers
        marking_guidance = mark_scheme.marking_guidance
    else:
        accepted_answers, marking_guidance = [], []

    return {
        "question_id": question.id,
        "question_number": question.question_number,
        "question_text": question.question_text,
        "question_type": question.question_type,
        "answer_text": answer.answer_text,
        "marks_available": question.marks,
        "marks_awarded": marks_awarded,
        "is_correct": is_correct,
        "accepted_answers": accepted_answers,
        "marking_guidance": marking_guidance,
        "notes": notes,
    }


def build_session_results(db: Session, session: PracticeSession) -> dict:
    """Total marks, percentage and question-level results of a session."""
    if session.status != "completed":
        raise PracticeSessionError(
            "Results are available once the exam has been submitted."
        )

    rows = db.execute(
        select(Question, StudentAnswer)
        .join(StudentAnswer, StudentAnswer.question_id == Question.id)
        .where(StudentAnswer.session_id == session.id)
        .order_by(Question.order_index)
    ).all()

    question_results = [build_question_result(question, answer) for question, answer in rows]

    total_marks = sum(result["marks_available"] for result in question_results)
    marks_awarded = sum(result["marks_awarded"] or 0 for result in question_results)
    unmarked_marks = sum(
        result["marks_available"]
        for result in question_results
        if result["marks_awarded"] is None
    )
    percentage = round(marks_awarded / total_marks * 100, 1) if total_marks else 0.0

    return {
        "session_id": session.id,
        "paper_id": session.paper_id,
        "paper_title": db.get(Paper, session.paper_id).title,
        "mode": session.mode,
        "started_at": session.started_at,
        "completed_at": session.completed_at,
        "total_marks": total_marks,
        "marks_awarded": marks_awarded,
        "percentage": percentage,
        "marking_complete": unmarked_marks == 0,
        "unmarked_marks": unmarked_marks,
        "question_count": len(question_results),
        "correct_count": sum(1 for r in question_results if r["is_correct"] is True),
        "incorrect_count": sum(1 for r in question_results if r["is_correct"] is False),
        "unanswered_count": sum(1 for r in question_results if r["answer_text"] is None),
        "questions": question_results,
    }
