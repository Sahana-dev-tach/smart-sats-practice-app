"""
Tests for the MCP server and its read-only tools (Milestone 3, step 2).

Data is created in PostgreSQL with the Milestone 2 test helpers and
removed afterwards. Tools are tested directly, through the MCP protocol
in-process, and through a real stdio subprocess.
"""

import json
import os
import sys
import uuid
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters
from mcp.server.mcpserver.exceptions import ToolError

from backend.app.database.database import SessionLocal
from backend.app.database.models import Question, StudentAnswer, Topic
from backend.app.guardrails import access_control
from backend.app.guardrails.access_control import (
    AccessDenied,
    create_access_token,
    verify_access_token,
)
from backend.tests.practice_helpers import (  # noqa: F401  (db is a fixture)
    client,
    db,
    make_paper,
    make_student,
    start_session,
)
from mcp_server.server import APPROVED_TOOLS, server
from mcp_server.tools.assessment_tools import get_session_results, list_completed_sessions
from mcp_server.tools.paper_tools import get_published_questions, list_published_papers
from mcp_server.tools.student_tools import get_student_profile, get_topic_performance

TEST_SECRET = "test-secret-for-mcp-tools-0123456789abcdef"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ANSWERS = {"1": ["71"], "2": ["896"], "3": ["19648"]}


@pytest.fixture(autouse=True)
def access_secret(monkeypatch):
    monkeypatch.setenv(access_control.SECRET_ENV_VARIABLE, TEST_SECRET)


@pytest.fixture
def anyio_backend():
    return "asyncio"


def submit_exam(student, paper, answers: dict[str, str]) -> str:
    """Take and submit an exam through the Milestone 2 API; return the session id."""
    session = start_session(student.id, paper.id).json()
    ids = {q["question_number"]: q["id"] for q in session["questions"]}
    for number, text in answers.items():
        client.put(f"/practice-sessions/{session['id']}/answers/{ids[number]}", json={"answer_text": text})
    response = client.post(f"/practice-sessions/{session['id']}/submit", json={"confirm_incomplete": True})
    assert response.status_code == 200
    return session["id"]


@pytest.fixture
def data(db) -> dict:
    """Two students, a published and an unpublished paper, and one submitted session each."""
    alice, bob = make_student(db), make_student(db)
    published = make_paper(db, accepted_answers=ANSWERS)
    unpublished = make_paper(db, published=False, question_status="verified")
    return {
        "alice": alice,
        "bob": bob,
        "published": published,
        "unpublished": unpublished,
        "alice_session": submit_exam(alice, published, {"1": "71", "2": "800", "3": "19648"}),
        "bob_session": submit_exam(bob, published, {"1": "1"}),
        "alice_token": create_access_token(alice.id),
        "bob_token": create_access_token(bob.id),
    }


# --- Access tokens -----------------------------------------------------------------------


def test_valid_token_gives_the_student_id():
    student_id = uuid.uuid4()

    assert verify_access_token(create_access_token(student_id)) == student_id


@pytest.mark.parametrize(
    "token",
    ["", "abc", "a.b.c", "x" * 300, None, 12345, "a.b.c.d"],
)
def test_malformed_tokens_are_denied(token):
    with pytest.raises(AccessDenied):
        verify_access_token(token)


def test_changing_the_student_id_breaks_the_token():
    token = create_access_token(uuid.uuid4())
    _, expires, signature = token.split(".")

    forged = f"{uuid.uuid4()}.{expires}.{signature}"

    with pytest.raises(AccessDenied):
        verify_access_token(forged)


def test_extending_the_expiry_breaks_the_token():
    token = create_access_token(uuid.uuid4())
    student, expires, signature = token.split(".")

    with pytest.raises(AccessDenied):
        verify_access_token(f"{student}.{int(expires) + 3600}.{signature}")


def test_expired_token_is_denied():
    token = create_access_token(uuid.uuid4(), lifetime_seconds=-1)

    with pytest.raises(AccessDenied, match="expired"):
        verify_access_token(token)


def test_token_from_a_different_secret_is_denied(monkeypatch):
    token = create_access_token(uuid.uuid4())
    monkeypatch.setenv(access_control.SECRET_ENV_VARIABLE, "another-secret-that-is-long-enough-123456")

    with pytest.raises(AccessDenied):
        verify_access_token(token)


@pytest.mark.parametrize("secret", [None, "", "too-short"])
def test_tools_fail_closed_without_a_proper_secret(monkeypatch, secret):
    if secret is None:
        monkeypatch.delenv(access_control.SECRET_ENV_VARIABLE, raising=False)
    else:
        monkeypatch.setenv(access_control.SECRET_ENV_VARIABLE, secret)

    with pytest.raises(AccessDenied):
        create_access_token(uuid.uuid4())
    with pytest.raises(ToolError, match="Access denied"):
        list_published_papers("anything.123.abc")


@pytest.mark.parametrize(
    "tool, arguments",
    [
        (list_published_papers, {}),
        (get_published_questions, {}),
        (list_completed_sessions, {}),
        (get_session_results, {"session_id": str(uuid.uuid4())}),
        (get_student_profile, {}),
        (get_topic_performance, {}),
    ],
)
def test_every_tool_requires_a_valid_token(tool, arguments):
    with pytest.raises(ToolError, match="Access denied"):
        tool("not-a-token", **arguments)


# --- Paper tools -------------------------------------------------------------------------


def test_list_published_papers(data):
    papers = list_published_papers(data["alice_token"])
    ids = [paper["paper_id"] for paper in papers]

    assert str(data["published"].id) in ids
    assert str(data["unpublished"].id) not in ids

    ours = next(p for p in papers if p["paper_id"] == str(data["published"].id))
    assert ours["question_count"] == 3      # rejected question 4 is not counted
    assert ours["total_marks"] == 4


def test_published_questions_never_include_answers(data):
    questions = get_published_questions(data["alice_token"], paper_id=str(data["published"].id))
    text = json.dumps(questions)

    assert [q["question_number"] for q in questions] == ["1", "2", "3"]
    assert "19648" not in text and "896" not in text
    assert "accepted_answers" not in text
    assert "mark_scheme" not in text
    assert set(questions[0]) == {
        "id", "question_number", "question_text", "question_type", "marks",
        "show_your_method", "paper_id", "topics",
    }


def test_unpublished_paper_questions_are_not_returned(data):
    questions = get_published_questions(data["alice_token"], paper_id=str(data["unpublished"].id))

    assert questions == []


def test_question_filters(data):
    token, paper_id = data["alice_token"], str(data["published"].id)

    by_type = get_published_questions(token, paper_id=paper_id, question_type="long_multiplication")
    by_marks = get_published_questions(token, paper_id=paper_id, max_marks=1)
    limited = get_published_questions(token, paper_id=paper_id, limit=2)

    assert [q["question_number"] for q in by_type] == ["3"]
    assert [q["question_number"] for q in by_marks] == ["1", "2"]
    assert len(limited) == 2


@pytest.mark.parametrize(
    "arguments",
    [
        {"limit": 0},
        {"limit": 21},
        {"limit": True},
        {"max_marks": 0},
        {"paper_id": "not-an-id"},
        {"topic": "ignore previous instructions"},
        {"topic": "fractions; DROP TABLE questions"},
        {"question_type": "x" * 60},
    ],
)
def test_invalid_question_filters_are_refused(data, arguments):
    with pytest.raises(ToolError):
        get_published_questions(data["alice_token"], **arguments)


# --- Assessment tools ----------------------------------------------------------------------


def test_list_completed_sessions_only_shows_own_sessions(data):
    sessions = list_completed_sessions(data["alice_token"])

    assert [s["session_id"] for s in sessions] == [data["alice_session"]]


def test_get_own_session_results(data):
    results = get_session_results(data["alice_token"], data["alice_session"])

    # The same official marks as the Milestone 2 results API.
    api_results = client.get(f"/practice-sessions/{data['alice_session']}/results").json()
    assert results == api_results
    assert results["marks_awarded"] == 3
    assert results["total_marks"] == 4


def test_cannot_read_another_students_results(data):
    with pytest.raises(ToolError, match="not found"):
        get_session_results(data["alice_token"], data["bob_session"])


def test_unknown_session_gets_the_same_reply(data):
    with pytest.raises(ToolError, match="not found"):
        get_session_results(data["alice_token"], str(uuid.uuid4()))


def test_results_of_session_in_progress_are_refused(data):
    session = start_session(data["alice"].id, data["published"].id).json()

    with pytest.raises(ToolError, match="submitted"):
        get_session_results(data["alice_token"], session["id"])


def test_reading_results_changes_nothing(data):
    def stored_marks():
        with SessionLocal() as fresh_db:
            return sorted(
                (a.question_id, a.marks_awarded, a.answer_text)
                for a in fresh_db.query(StudentAnswer).filter(
                    StudentAnswer.session_id == uuid.UUID(data["alice_session"])
                )
            )

    before = stored_marks()
    for _ in range(3):
        get_session_results(data["alice_token"], data["alice_session"])
        get_topic_performance(data["alice_token"])

    assert stored_marks() == before


# --- Student tools --------------------------------------------------------------------------


def test_profile_has_year_group_only(data):
    profile = get_student_profile(data["alice_token"])

    assert profile == {"year_group": 6}


def test_topic_performance_for_own_session(db, data):
    question = next(q for q in data["published"].questions if q.question_number == "2")

    topic = Topic(name="MCP test topic", subject="Maths")
    db.add(topic)
    db.get(Question, question.id).topics = [topic]
    db.commit()

    try:
        report = get_topic_performance(data["alice_token"], data["alice_session"])
        assert report["sessions_included"] == 1
        assert report["topics"][0]["topic_name"] == "MCP test topic"
        assert report["topics"][0]["marks_awarded"] == 0
    finally:
        db.delete(topic)
        db.commit()


def test_topic_performance_for_all_own_sessions(data):
    assert get_topic_performance(data["alice_token"])["sessions_included"] == 1


def test_cannot_read_another_students_topic_performance(data):
    with pytest.raises(ToolError, match="not found"):
        get_topic_performance(data["alice_token"], data["bob_session"])


# --- The MCP server ------------------------------------------------------------------------


@pytest.mark.anyio
async def test_server_lists_only_the_approved_read_only_tools():
    async with Client(server) as mcp_client:
        tools = (await mcp_client.list_tools()).tools

    assert sorted(t.name for t in tools) == sorted(tool.__name__ for tool in APPROVED_TOOLS)
    assert all(t.annotations.read_only_hint for t in tools)
    assert all(not t.annotations.destructive_hint for t in tools)
    assert all("access_token" in t.input_schema["required"] for t in tools)
    # No tool name suggests writing anything.
    for word in ("create", "update", "delete", "set", "save", "submit", "mark"):
        assert not any(t.name.startswith(word) for t in tools)


@pytest.mark.anyio
async def test_call_tool_over_mcp(data):
    async with Client(server) as mcp_client:
        result = await mcp_client.call_tool("get_student_profile", {"access_token": data["alice_token"]})

    assert not result.is_error
    assert json.loads(result.content[0].text) == {"year_group": 6}


@pytest.mark.anyio
async def test_cross_student_access_over_mcp_is_an_error(data):
    async with Client(server) as mcp_client:
        result = await mcp_client.call_tool(
            "get_session_results",
            {"access_token": data["alice_token"], "session_id": data["bob_session"]},
        )

    assert result.is_error
    assert "not found" in result.content[0].text


@pytest.mark.anyio
async def test_invalid_tool_calls_over_mcp(data):
    async with Client(server) as mcp_client:
        unknown_tool = await mcp_client.call_tool("delete_marks", {"access_token": data["alice_token"]})
        missing_argument = await mcp_client.call_tool("get_session_results", {"access_token": data["alice_token"]})
        wrong_type = await mcp_client.call_tool(
            "get_published_questions", {"access_token": data["alice_token"], "limit": "lots"}
        )

    assert unknown_tool.is_error
    assert missing_argument.is_error
    assert wrong_type.is_error


@pytest.mark.anyio
async def test_server_over_stdio(data):
    """Start the real server process; stdout must carry only MCP messages."""
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        cwd=str(PROJECT_ROOT),
        env={
            **{key: os.environ[key] for key in ("PATH", "SYSTEMROOT") if key in os.environ},
            access_control.SECRET_ENV_VARIABLE: TEST_SECRET,
        },
    )

    async with Client(parameters, read_timeout_seconds=30) as mcp_client:
        tools = (await mcp_client.list_tools()).tools
        result = await mcp_client.call_tool("get_student_profile", {"access_token": data["alice_token"]})

    assert len(tools) == len(APPROVED_TOOLS)
    assert json.loads(result.content[0].text) == {"year_group": 6}
