"""
Smart SATs Practice MCP server.

An independent server that gives AI agents a small set of approved,
READ-ONLY tools. There are deliberately no tools that create, change or
delete anything, so an agent cannot alter questions, mark schemes,
answers or marks.

Every tool needs an access token created by the FastAPI server for one
student (see backend/app/guardrails/access_control.py).

Run it over stdio from the project root:
    uv run python -m mcp_server.server
"""

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from backend.app.database.database import engine
from mcp_server.tools.assessment_tools import get_session_results, list_completed_sessions
from mcp_server.tools.paper_tools import get_published_questions, list_published_papers
from mcp_server.tools.student_tools import get_student_profile, get_topic_performance

READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

# The complete list of tools agents are allowed to use.
APPROVED_TOOLS = [
    list_published_papers,
    get_published_questions,
    list_completed_sessions,
    get_session_results,
    get_student_profile,
    get_topic_performance,
]

server = MCPServer(
    name="smart-sats-practice",
    instructions=(
        "Read-only tools for KS2 maths practice. Every tool needs the "
        "access_token you were given; it limits you to one student's data."
    ),
)

for tool in APPROVED_TOOLS:
    server.add_tool(tool, annotations=READ_ONLY)


if __name__ == "__main__":
    # The database engine logs every SQL statement to stdout when echo is on.
    # Over stdio, stdout carries the MCP messages, so logging must be off.
    # (Only here: importing this module, as the FastAPI app does, changes nothing.)
    engine.echo = False
    server.run("stdio")
