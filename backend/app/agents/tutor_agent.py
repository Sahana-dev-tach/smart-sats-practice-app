"""
Tutor Agent: explains a question from a submitted practice session step by
step, and writes similar practice questions.

Our code reads the question, the student's answer and the official answer
through the MCP tools and gives them to the AI. The AI itself is given no
tools. What it writes is checked before a student sees it:

- an explanation must be safe, kind, short, and arrive at the OFFICIAL
  answer, so it can never teach a different "correct" answer;
- every practice question is re-calculated in Python, and dropped if the
  AI's answer is wrong or cannot be checked.

Practice questions are extra practice only: they are never saved as
official questions and never marked.
"""

import logging

from agno.agent import Agent
from agno.models.base import Model
from pydantic import BaseModel, Field

from backend.app.agents.common import SHARED_RULES, StudentToolbox, default_model, run_agent
from backend.app.guardrails.input_validation import (
    clean_text,
    validate_student_message,
    wrap_untrusted,
)
from backend.app.guardrails.output_validation import (
    contradicts_official_score,
    validate_explanation,
    validate_generated_question,
    validate_tutor_text,
)
from backend.app.guardrails.safety_rules import (
    FALLBACK_EXPLANATION,
    FALLBACK_PRACTICE_QUESTIONS,
    MAX_GENERATED_QUESTIONS,
)

logger = logging.getLogger(__name__)

# Only our code uses this tool; the AI is given none.
TUTOR_AGENT_TOOLS = {"get_session_results"}

DEFAULT_ENCOURAGEMENT = "Keep going. Every mistake helps you learn!"
PRACTICE_MESSAGE = "Here are some questions like this one to practise. Check your answers when you finish."

TUTOR_AGENT_INSTRUCTIONS = SHARED_RULES + [
    "Your job: help a student understand one question from a practice paper "
    "they have already submitted.",
    "The official correct answer is given to you and it is always right. Never "
    "say it is wrong and never give a different answer.",
    "Never say the student's answer should get more marks. Marks are final.",
]

EXPLAIN_TASK = [
    "Explain how to solve the question in 3 to 6 short steps, one idea per step.",
    "The last step must state the official correct answer.",
    "If the student's answer was wrong, gently point out where it may have gone wrong.",
    "Put one short, encouraging sentence in 'encouragement'.",
]

PRACTICE_TASK = [
    "Write new practice questions like the given question: the same kind of "
    "calculation with different numbers, at the same level of difficulty.",
    "Write each question as a plain calculation using only numbers and the signs "
    "+ − × ÷, for example '472 − 158 ='. No word problems.",
    "Give the exact answer to each question in 'answer', as a number only.",
]


class TutorExplanation(BaseModel):
    """What the AI must return for an explanation."""

    steps: list[str] = Field(description="3 to 6 short steps. The last one states the official answer.")
    encouragement: str = Field(description="One short, kind sentence.")


class GeneratedQuestion(BaseModel):
    question_text: str
    answer: str


class GeneratedQuestions(BaseModel):
    """What the AI must return for practice questions."""

    questions: list[GeneratedQuestion]


class ExplanationResult(BaseModel):
    """What the rest of the app receives. The question data is always official."""

    question_number: str | None = None
    question_text: str | None = None
    student_answer: str | None = None
    correct_answers: list[str] = Field(default_factory=list)
    marks_awarded: int | None = None
    marks_available: int | None = None
    steps: list[str] = Field(default_factory=list)
    message: str
    used_fallback: bool = False
    blocked_reason: str | None = None


class PracticeQuestionsResult(BaseModel):
    """AI-written practice questions, each checked by Python. Never official questions."""

    based_on_question_number: str | None = None
    questions: list[GeneratedQuestion] = Field(default_factory=list)
    message: str
    used_fallback: bool = False
    blocked_reason: str | None = None


def create_tutor_agent(output_schema: type[BaseModel], model: Model | None = None) -> Agent:
    """An Agno agent with no tools: it only sees what our code gives it."""
    task = EXPLAIN_TASK if output_schema is TutorExplanation else PRACTICE_TASK
    return Agent(
        name="Tutor Agent",
        role="Explains KS2 maths questions step by step and writes similar practice questions.",
        model=model or default_model(),
        tools=[],
        instructions=TUTOR_AGENT_INSTRUCTIONS + task,
        output_schema=output_schema,
        telemetry=False,
    )


async def find_question(
    toolbox: StudentToolbox, session_id: str, question_number: str
) -> tuple[dict | None, str | None]:
    """
    The official result for one question of a submitted session, read through
    the MCP tools. Returns (question, None) or (None, a message saying why not).
    """
    try:
        results = await toolbox.call("get_session_results", session_id=session_id)
    except LookupError as error:
        return None, str(error).split(": ", 1)[-1]

    for question in results["questions"]:
        if question["question_number"] == str(question_number).strip():
            return question, None
    return None, "That question is not in this practice session."


def describe_question(question: dict) -> str:
    """The official question data for the prompt, marked as untrusted."""
    student_answer = question["answer_text"] or "(no answer)"
    return (
        f"Question {question['question_number']} "
        f"(worth {question['marks_available']} marks):\n"
        f"{wrap_untrusted('question', question['question_text'])}\n"
        f"Student's answer:\n{wrap_untrusted('student_answer', student_answer)}\n"
        f"Official correct answer:\n{wrap_untrusted('official_answer', ' or '.join(question['accepted_answers']))}\n"
        f"Marks awarded: {question['marks_awarded']}"
    )


def states_wrong_score(text: str, question: dict) -> bool:
    """True if the text states a score that is not this question's official mark."""
    awarded, available = question["marks_awarded"], question["marks_available"]
    if awarded is None:
        awarded = -1  # not marked yet, so no score may be stated at all
    percentage = 100 * awarded / available if available else 0
    return contradicts_official_score(text, awarded, available, percentage)


def official_explanation(question: dict, **details) -> ExplanationResult:
    """Copy the official question data; add the given details."""
    return ExplanationResult(
        question_number=question["question_number"],
        question_text=question["question_text"],
        student_answer=question["answer_text"],
        correct_answers=question["accepted_answers"],
        marks_awarded=question["marks_awarded"],
        marks_available=question["marks_available"],
        **details,
    )


async def explain_question(
    toolbox: StudentToolbox,
    session_id: str,
    question_number: str,
    request: str | None = None,
    model: Model | None = None,
) -> ExplanationResult:
    """Explain, step by step, one question from the student's submitted session."""
    request_check = validate_student_message(request)
    if not request_check.ok:
        return ExplanationResult(message=request_check.message, blocked_reason=request_check.reason)

    question, problem = await find_question(toolbox, session_id, question_number)
    if question is None:
        return ExplanationResult(message=problem, blocked_reason="question_not_available")

    prompt = (
        f"{describe_question(question)}\n"
        f"The student's question:\n"
        f"{wrap_untrusted('student_request', request_check.cleaned_text or 'How do I do this question?')}"
    )
    explanation = await run_agent(create_tutor_agent(TutorExplanation, model), prompt, TutorExplanation)

    if explanation is not None:
        steps_check = validate_explanation(explanation.steps, question["accepted_answers"])
        if steps_check.ok and states_wrong_score(steps_check.cleaned_text, question):
            steps_check.ok, steps_check.reason = False, "states_wrong_score"
        if steps_check.ok:
            encouragement = validate_tutor_text(explanation.encouragement)
            message_ok = encouragement.ok and not states_wrong_score(encouragement.cleaned_text, question)
            return official_explanation(
                question,
                steps=steps_check.cleaned_text.split("\n"),
                message=encouragement.cleaned_text if message_ok else DEFAULT_ENCOURAGEMENT,
            )
        logger.warning("Tutor Agent explanation rejected: %s", steps_check.reason)

    return official_explanation(question, message=FALLBACK_EXPLANATION, used_fallback=True)


def check_generated_questions(
    generated: GeneratedQuestions, original_question_text: str, count: int
) -> list[GeneratedQuestion]:
    """Keep only questions whose answers Python agrees with; no repeats, not the original."""
    seen = {" ".join(clean_text(original_question_text).split())}
    accepted = []

    for question in generated.questions:
        check = validate_generated_question(question.question_text, question.answer)
        if not check.ok:
            logger.info("Generated question dropped: %s", check.reason)
            continue
        text = " ".join(check.cleaned_text.split())
        if text in seen:
            continue
        seen.add(text)
        accepted.append(GeneratedQuestion(question_text=text, answer=clean_text(question.answer)))

    return accepted[:count]


async def make_practice_questions(
    toolbox: StudentToolbox,
    session_id: str,
    question_number: str,
    count: int = 3,
    model: Model | None = None,
) -> PracticeQuestionsResult:
    """Write up to `count` checked practice questions like one from the student's session."""
    if not 1 <= count <= MAX_GENERATED_QUESTIONS:
        return PracticeQuestionsResult(
            message=f"Please ask for between 1 and {MAX_GENERATED_QUESTIONS} questions.",
            blocked_reason="invalid_question_count",
        )

    question, problem = await find_question(toolbox, session_id, question_number)
    if question is None:
        return PracticeQuestionsResult(message=problem, blocked_reason="question_not_available")

    prompt = (
        f"Write {count} practice questions like this one:\n"
        f"{wrap_untrusted('question', question['question_text'])}"
    )
    generated = await run_agent(create_tutor_agent(GeneratedQuestions, model), prompt, GeneratedQuestions)

    questions = check_generated_questions(generated, question["question_text"], count) if generated else []
    if not questions:
        return PracticeQuestionsResult(
            based_on_question_number=question["question_number"],
            message=FALLBACK_PRACTICE_QUESTIONS,
            used_fallback=True,
        )

    return PracticeQuestionsResult(
        based_on_question_number=question["question_number"],
        questions=questions,
        message=PRACTICE_MESSAGE,
    )
