"""
Input checks shared by all MCP tools.

Every problem raises ToolError with a short, safe message. The messages
never reveal whether another student's data exists.
"""

import re
import uuid

from mcp.server.mcpserver.exceptions import ToolError

from backend.app.guardrails.access_control import AccessDenied, verify_access_token
from backend.app.guardrails.input_validation import contains_prompt_injection

FILTER_TEXT_PATTERN = re.compile(r"^[A-Za-z0-9 _\-']{1,50}$")


def get_student_id(access_token: str) -> uuid.UUID:
    """The student the token was issued for. The AI cannot choose this."""
    try:
        return verify_access_token(access_token)
    except AccessDenied as exc:
        raise ToolError("Access denied.") from exc


def parse_id(value: str, name: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except ValueError as exc:
        raise ToolError(f"{name} must be a valid id.") from exc


def check_filter_text(value: str | None, name: str) -> str | None:
    """Short plain-text filters only (e.g. a topic name or question type)."""
    if value is None or not value.strip():
        return None
    value = value.strip()
    if not FILTER_TEXT_PATTERN.fullmatch(value) or contains_prompt_injection(value):
        raise ToolError(f"{name} must be a short name using letters and numbers.")
    return value


def check_range(value: int, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ToolError(f"{name} must be a whole number from {minimum} to {maximum}.")
    return value
