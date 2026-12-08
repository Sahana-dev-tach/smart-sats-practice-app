"""
Weak-topic tracking.

For every topic, add up the marks available and the marks awarded on the
questions of that topic in a student's submitted sessions. A topic needs
improvement when:
- the student scored less than 60% of its marks, and
- at least 2 answers on that topic have been marked, so that a single
  slip does not label a whole topic as weak.

Only marked answers count. Unanswered questions score 0 and count as
incorrect; questions waiting for an administrator to mark are skipped.
A question with several topics counts towards each of them.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.models import PracticeSession, Question, StudentAnswer, Topic
from backend.app.database.models.associations import question_topics

WEAK_TOPIC_PERCENTAGE = 60
MIN_ANSWERS_FOR_WEAK_TOPIC = 2


def needs_improvement(percentage: float, answers_marked: int) -> bool:
    """True when a topic's score is low enough, on enough answers, to flag it."""
    return (
        percentage < WEAK_TOPIC_PERCENTAGE
        and answers_marked >= MIN_ANSWERS_FOR_WEAK_TOPIC
    )


def calculate_topic_performance(db: Session, session_ids: list) -> dict:
    """
    Topic performance across the given (submitted) sessions.

    Returns {"topics": [...], "untagged_question_count": int}. Topics are
    sorted weakest first.
    """
    marked_answers = db.execute(
        select(StudentAnswer.marks_awarded, Question.id, Question.marks)
        .join(Question, StudentAnswer.question_id == Question.id)
        .join(PracticeSession, StudentAnswer.session_id == PracticeSession.id)
        .where(
            StudentAnswer.session_id.in_(session_ids),
            PracticeSession.status == "completed",
            StudentAnswer.marks_awarded.is_not(None),
        )
    ).all()

    # Which topics each answered question belongs to.
    question_ids = {question_id for _, question_id, _ in marked_answers}
    topics_by_question: dict = {}
    topic_names: dict = {}
    for question_id, topic_id, topic_name in db.execute(
        select(question_topics.c.question_id, Topic.id, Topic.name)
        .join(Topic, Topic.id == question_topics.c.topic_id)
        .where(question_topics.c.question_id.in_(question_ids))
    ):
        topics_by_question.setdefault(question_id, []).append(topic_id)
        topic_names[topic_id] = topic_name

    totals: dict = {}
    untagged_questions = set()

    for marks_awarded, question_id, marks_available in marked_answers:
        topic_ids = topics_by_question.get(question_id, [])
        if not topic_ids:
            untagged_questions.add(question_id)

        for topic_id in topic_ids:
            topic = totals.setdefault(
                topic_id,
                {"answers": 0, "incorrect": 0, "available": 0, "awarded": 0},
            )
            topic["answers"] += 1
            topic["available"] += marks_available
            topic["awarded"] += marks_awarded
            if marks_awarded < marks_available:
                topic["incorrect"] += 1

    topics = []
    for topic_id, topic in totals.items():
        percentage = round(topic["awarded"] / topic["available"] * 100, 1)
        topics.append(
            {
                "topic_id": topic_id,
                "topic_name": topic_names[topic_id],
                "answers_marked": topic["answers"],
                "incorrect_count": topic["incorrect"],
                "marks_available": topic["available"],
                "marks_awarded": topic["awarded"],
                "percentage": percentage,
                "needs_improvement": needs_improvement(percentage, topic["answers"]),
            }
        )

    topics.sort(key=lambda topic: (topic["percentage"], topic["topic_name"]))

    return {"topics": topics, "untagged_question_count": len(untagged_questions)}


def build_weak_topic_report(db: Session, sessions: list[PracticeSession]) -> dict:
    """Weak-topic report for a list of sessions (only submitted ones count)."""
    completed_ids = [session.id for session in sessions if session.status == "completed"]
    performance = calculate_topic_performance(db, completed_ids)

    return {
        "sessions_included": len(completed_ids),
        "weak_topic_percentage": WEAK_TOPIC_PERCENTAGE,
        "min_answers_for_weak_topic": MIN_ANSWERS_FOR_WEAK_TOPIC,
        "untagged_question_count": performance["untagged_question_count"],
        "weak_topics": [
            topic["topic_name"] for topic in performance["topics"] if topic["needs_improvement"]
        ],
        "topics": performance["topics"],
    }
