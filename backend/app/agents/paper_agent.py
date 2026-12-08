"""
Paper Agent: picks suitable published questions for a student to practise.

The AI only chooses question ids from what the MCP tools returned. The
questions given back to the student are copied from those tool results,
never from the AI's text, so the AI cannot invent or alter a question.
If anything goes wrong, a simple non-AI selection is used instead.
"""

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
from backend.app.guardrails.input_validation import (
    validate_student_message,
    validate_subject,
    validate_year_group,
    wrap_untrusted,
)
from backend.app.guardrails.output_validation import validate_tutor_text

logger = logging.getLogger(__name__)

# The MCP tools this agent may use. The profile is read by our code, not the AI.
PAPER_AGENT_TOOLS = {"list_published_papers", "get_published_questions", "get_student_profile"}

MIN_QUESTIONS = 1
MAX_QUESTIONS = 10
DEFAULT_MESSAGE = "Here are some questions to practise. Take your time and show your working."

PAPER_AGENT_INSTRUCTIONS = SHARED_RULES + [
    "Your job: choose published practice questions that suit the student.",
    "Use list_papers and find_questions to look at the questions. Only choose "
    "question ids that find_questions returned. Never make up questions or ids.",
    "Choose questions that match what the student asked for, such as a topic or "
    "question type. If nothing matches, choose a mix of questions.",
    "For Years 4 and 5, prefer questions worth 1 mark.",
    "Write one or two short, encouraging sentences in 'message'. Do not include "
    "any answers.",
]


class PaperSelection(BaseModel):
    """What the AI must return."""

    question_ids: list[str] = Field(description="Ids of the chosen questions, in order.")
    message: str = Field(description="One or two short, friendly sentences for the student.")


class PaperAgentResult(BaseModel):
    """What the rest of the app receives."""

    questions: list[dict]
    message: str
    used_fallback: bool = False
    blocked_reason: str | None = None


def create_paper_agent(toolbox: StudentToolbox, model: Model | None = None) -> Agent:
    """An Agno agent that can only use the paper tools in this toolbox."""

    async def list_papers() -> str:
        """List the published KS2 maths papers a student can practise."""
        return await toolbox.call_for_ai("list_published_papers")

    async def find_questions(
        paper_id: str | None = None,
        topic: str | None = None,
        question_type: str | None = None,
        max_marks: int | None = None,
        limit: int = 10,
    ) -> str:
        """Find published questions. Answers are never included.

        Args:
            paper_id: Only questions from this paper.
            topic: Only questions tagged with this topic, for example "Fractions".
            question_type: Only this type of question, for example "subtraction".
            max_marks: Only questions worth at most this many marks.
            limit: How many questions to return, from 1 to 20.
        """
        return await toolbox.call_for_ai(
            "get_published_questions",
            paper_id=paper_id,
            topic=topic,
            question_type=question_type,
            max_marks=max_marks,
            limit=limit,
        )

    return Agent(
        name="Paper Agent",
        role="Chooses published KS2 maths questions for a student to practise.",
        model=model or default_model(),
        tools=[list_papers, find_questions],
        tool_call_limit=MAX_TOOL_CALLS_PER_RUN,
        instructions=PAPER_AGENT_INSTRUCTIONS,
        output_schema=PaperSelection,
        telemetry=False,
    )


def build_prompt(year_group: int, subject: str, question_count: int, request: str | None) -> str:
    return (
        f"Student year group: {year_group}\n"
        f"Subject: {subject}\n"
        f"Number of questions to choose: {question_count}\n"
        f"What the student asked for:\n{wrap_untrusted('student_request', request or 'Any questions.')}"
    )


def questions_found(toolbox: StudentToolbox) -> dict[str, dict]:
    """Every question the tools returned during this run, by id."""
    found = {}
    for call in toolbox.calls:
        if call["tool"] == "get_published_questions":
            for question in call["data"]:
                found[question["id"]] = question
    return found


def check_selection(
    selection: PaperSelection, toolbox: StudentToolbox, question_count: int
) -> PaperAgentResult | None:
    """Turn the AI's choice into official questions; None if it is not usable."""
    found = questions_found(toolbox)

    chosen = []
    for question_id in dict.fromkeys(selection.question_ids):  # keeps order, drops repeats
        if question_id in found:
            chosen.append(found[question_id])
        else:
            logger.warning("Paper Agent chose a question id the tools did not return")
    chosen = chosen[:question_count]

    if not chosen:
        return None

    message_check = validate_tutor_text(selection.message)
    message = message_check.cleaned_text if message_check.ok else DEFAULT_MESSAGE
    return PaperAgentResult(questions=chosen, message=message)


async def fallback_selection(toolbox: StudentToolbox, question_count: int) -> PaperAgentResult:
    """Pick questions without AI: ones already found, or the first published ones."""
    questions = list(questions_found(toolbox).values())
    if not questions:
        try:
            questions = await toolbox.call("get_published_questions", limit=question_count)
        except Exception:
            logger.exception("Fallback question selection failed")
            questions = []

    return PaperAgentResult(
        questions=questions[:question_count],
        message=DEFAULT_MESSAGE,
        used_fallback=True,
    )


async def select_practice_questions(
    toolbox: StudentToolbox,
    request: str | None = None,
    subject: str = "Maths",
    question_count: int = 5,
    model: Model | None = None,
) -> PaperAgentResult:
    """Choose published questions for the student this toolbox belongs to."""
    if not MIN_QUESTIONS <= question_count <= MAX_QUESTIONS:
        return PaperAgentResult(
            questions=[],
            message=f"Please ask for between {MIN_QUESTIONS} and {MAX_QUESTIONS} questions.",
            blocked_reason="invalid_question_count",
        )

    for check in (validate_student_message(request), validate_subject(subject)):
        if not check.ok:
            return PaperAgentResult(questions=[], message=check.message, blocked_reason=check.reason)

    # The year group comes from the student's own record, not from the request.
    try:
        profile = await toolbox.call("get_student_profile")
    except LookupError:
        return PaperAgentResult(
            questions=[], message="Sorry, the AI tutor is not available.", blocked_reason="access_denied"
        )
    year_check = validate_year_group(profile["year_group"])
    if not year_check.ok:
        return PaperAgentResult(questions=[], message=year_check.message, blocked_reason=year_check.reason)

    cleaned_request = validate_student_message(request).cleaned_text
    agent = create_paper_agent(toolbox, model)
    prompt = build_prompt(profile["year_group"], subject, question_count, cleaned_request)

    selection = await run_agent(agent, prompt, PaperSelection)
    result = check_selection(selection, toolbox, question_count) if selection else None
    return result or await fallback_selection(toolbox, question_count)
