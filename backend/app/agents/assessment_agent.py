"""
Assessment Agent: explains a submitted practice session to the student -
what went well, which questions went wrong and what to practise next.

Marks are never worked out or changed here. The official marks,
percentage and weak topics are read from the MCP tools (which use the
Milestone 2 marking and results services) and copied into the result
by our code. The AI only writes the words around them, and every piece
of its text is checked: it must be safe and kind, and any score it
mentions must match the official one.
"""

import json
import logging

from agno.agent import Agent
from agno.models.base import Model
from pydantic import BaseModel, Field

from backend.app.agents.common import (
    MAX_TOOL_CALLS_PER_RUN,
    SHARED_RULES,
    StudentToolbox,
    default_model,
    run_agent,
)
from backend.app.guardrails.input_validation import validate_student_message, wrap_untrusted
from backend.app.guardrails.output_validation import (
    contradicts_official_score,
    validate_tutor_text,
)
from backend.app.guardrails.safety_rules import FALLBACK_ANALYSIS

logger = logging.getLogger(__name__)

ASSESSMENT_AGENT_TOOLS = {"list_completed_sessions", "get_session_results", "get_topic_performance"}

MAX_STRENGTHS = 3
MAX_MISTAKES = 5
MAX_NEXT_STEPS = 3
FALLBACK_MISTAKE_NOTE = "Have another look at this question and compare it with the correct answer."

ASSESSMENT_AGENT_INSTRUCTIONS = SHARED_RULES + [
    "Your job: help the student understand the results of a practice paper "
    "they have already submitted.",
    "The official results and topic report are given to you. They are final. "
    "Never work out, change or guess marks. If you mention the score, use the "
    "official numbers exactly.",
    "summary: two or three short sentences about how it went. Be encouraging.",
    "strengths: up to 3 short sentences about what went well.",
    "mistakes: up to 5 questions the student got wrong or left blank. Use the "
    "question_number from the results and say briefly what to check next time.",
    "next_steps: up to 3 short, practical ideas, based on the weak topics.",
    "You may use the tools to look at the student's earlier sessions, to see "
    "if they are improving.",
]


class MistakeNote(BaseModel):
    question_number: str
    note: str


class AssessmentFeedback(BaseModel):
    """What the AI must return."""

    summary: str = Field(description="Two or three short, encouraging sentences.")
    strengths: list[str] = Field(default_factory=list)
    mistakes: list[MistakeNote] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)


class AssessmentResult(BaseModel):
    """What the rest of the app receives. The numbers are always official."""

    session_id: str | None = None
    marks_awarded: int | None = None
    total_marks: int | None = None
    percentage: float | None = None
    marking_complete: bool | None = None
    weak_topics: list[str] = Field(default_factory=list)
    summary: str
    strengths: list[str] = Field(default_factory=list)
    mistakes: list[MistakeNote] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    used_fallback: bool = False
    blocked_reason: str | None = None


def create_assessment_agent(toolbox: StudentToolbox, model: Model | None = None) -> Agent:
    """An Agno agent that can only read this student's own results."""

    async def list_my_sessions() -> str:
        """List the student's submitted practice sessions."""
        return await toolbox.call_for_ai("list_completed_sessions")

    async def get_my_results(session_id: str) -> str:
        """Official results of one of the student's submitted sessions.

        Args:
            session_id: The id of the session.
        """
        return await toolbox.call_for_ai("get_session_results", session_id=session_id)

    async def get_my_topic_performance(session_id: str | None = None) -> str:
        """Marks by topic for one session, or for all sessions if no id is given.

        Args:
            session_id: The id of one session, or leave empty for all sessions.
        """
        return await toolbox.call_for_ai("get_topic_performance", session_id=session_id)

    return Agent(
        name="Assessment Agent",
        role="Explains a student's official practice results: strengths, mistakes and weak topics.",
        model=model or default_model(),
        tools=[list_my_sessions, get_my_results, get_my_topic_performance],
        tool_call_limit=MAX_TOOL_CALLS_PER_RUN,
        instructions=ASSESSMENT_AGENT_INSTRUCTIONS,
        output_schema=AssessmentFeedback,
        telemetry=False,
    )


def build_prompt(results: dict, topic_report: dict, request: str | None) -> str:
    return (
        f"Session id: {results['session_id']}\n"
        f"Official results:\n{wrap_untrusted('official_results', json.dumps(results, ensure_ascii=False))}\n"
        f"Topic report for this session:\n"
        f"{wrap_untrusted('topic_report', json.dumps(topic_report, ensure_ascii=False))}\n"
        f"The student's question:\n{wrap_untrusted('student_request', request or 'How did I do?')}"
    )


def wrong_question_numbers(results: dict) -> list[str]:
    """Questions the official marking found wrong or unanswered, in paper order."""
    return [
        q["question_number"]
        for q in results["questions"]
        if q["is_correct"] is False or q["answer_text"] is None
    ]


def is_acceptable(text: str, results: dict) -> str | None:
    """The cleaned text if it passes every output check, otherwise None."""
    check = validate_tutor_text(text)
    if not check.ok:
        logger.warning("Assessment Agent text rejected: %s", check.reason)
        return None
    if contradicts_official_score(
        check.cleaned_text, results["marks_awarded"], results["total_marks"], results["percentage"]
    ):
        logger.warning("Assessment Agent stated a score that is not the official one")
        return None
    return check.cleaned_text


def official_result(results: dict, topic_report: dict, **feedback) -> AssessmentResult:
    """Copy the official numbers from the tool data; add the given feedback."""
    return AssessmentResult(
        session_id=results["session_id"],
        marks_awarded=results["marks_awarded"],
        total_marks=results["total_marks"],
        percentage=results["percentage"],
        marking_complete=results["marking_complete"],
        weak_topics=topic_report["weak_topics"],
        **feedback,
    )


def check_feedback(
    feedback: AssessmentFeedback, results: dict, topic_report: dict
) -> AssessmentResult | None:
    """Keep only the parts of the AI's feedback that pass the checks; None if the summary fails."""
    summary = is_acceptable(feedback.summary, results)
    if summary is None:
        return None

    strengths = [s for s in (is_acceptable(t, results) for t in feedback.strengths) if s]
    next_steps = [s for s in (is_acceptable(t, results) for t in feedback.next_steps) if s]

    wrong = set(wrong_question_numbers(results))
    mistakes, seen = [], set()
    for mistake in feedback.mistakes:
        note = is_acceptable(mistake.note, results)
        # Only questions the official marking says were wrong, each once.
        if mistake.question_number in wrong and mistake.question_number not in seen and note:
            mistakes.append(MistakeNote(question_number=mistake.question_number, note=note))
            seen.add(mistake.question_number)

    return official_result(
        results,
        topic_report,
        summary=summary,
        strengths=strengths[:MAX_STRENGTHS],
        mistakes=mistakes[:MAX_MISTAKES],
        next_steps=next_steps[:MAX_NEXT_STEPS],
    )


def fallback_feedback(results: dict, topic_report: dict) -> AssessmentResult:
    """Feedback without AI, built only from the official data."""
    mistakes = [
        MistakeNote(question_number=number, note=FALLBACK_MISTAKE_NOTE)
        for number in wrong_question_numbers(results)[:MAX_MISTAKES]
    ]
    next_steps = [f"Practise more {topic} questions." for topic in topic_report["weak_topics"]]
    return official_result(
        results,
        topic_report,
        summary=FALLBACK_ANALYSIS,
        mistakes=mistakes,
        next_steps=next_steps[:MAX_NEXT_STEPS],
        used_fallback=True,
    )


async def analyse_session(
    toolbox: StudentToolbox,
    session_id: str,
    request: str | None = None,
    model: Model | None = None,
) -> AssessmentResult:
    """Explain the official results of one of this student's submitted sessions."""
    request_check = validate_student_message(request)
    if not request_check.ok:
        return AssessmentResult(summary=request_check.message, blocked_reason=request_check.reason)

    # Our code reads the official data first. The server refuses other
    # students' sessions and sessions that have not been submitted.
    try:
        results = await toolbox.call("get_session_results", session_id=session_id)
        topic_report = await toolbox.call("get_topic_performance", session_id=session_id)
    except LookupError as error:
        message = str(error).split(": ", 1)[-1]
        return AssessmentResult(summary=message, blocked_reason="session_not_available")

    agent = create_assessment_agent(toolbox, model)
    prompt = build_prompt(results, topic_report, request_check.cleaned_text)

    feedback = await run_agent(agent, prompt, AssessmentFeedback)
    result = check_feedback(feedback, results, topic_report) if feedback else None
    return result or fallback_feedback(results, topic_report)
