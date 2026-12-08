"""
Short-lived access tokens that limit AI tools to ONE student's data.

The FastAPI server decides which student a request is for and creates a
token for them. The AI agent passes the token to the MCP tools, and the
tools read the student id from the verified token, never from an argument
the AI chose. The AI cannot change the student id without breaking the
signature, so it cannot read another student's data.

Token format:  <student_id>.<expiry unix time>.<HMAC-SHA256 signature>

The signing secret comes from the AI_TOOL_ACCESS_SECRET environment
variable. Without a (long enough) secret, no tokens can be created or
accepted: the tools fail closed.
"""

import hashlib
import hmac
import os
import time
import uuid

SECRET_ENV_VARIABLE = "AI_TOOL_ACCESS_SECRET"
MIN_SECRET_LENGTH = 32
TOKEN_LIFETIME_SECONDS = 15 * 60


class AccessDenied(Exception):
    """The token is missing, invalid, expired or the secret is not set."""


def _get_secret() -> bytes:
    secret = os.getenv(SECRET_ENV_VARIABLE, "")
    if len(secret) < MIN_SECRET_LENGTH:
        raise AccessDenied(
            f"{SECRET_ENV_VARIABLE} must be set to at least {MIN_SECRET_LENGTH} characters."
        )
    return secret.encode()


def _sign(payload: str) -> str:
    return hmac.new(_get_secret(), payload.encode(), hashlib.sha256).hexdigest()


def create_access_token(student_id: uuid.UUID, lifetime_seconds: int = TOKEN_LIFETIME_SECONDS) -> str:
    """Create a token that lets AI tools read this student's data only."""
    expires_at = int(time.time()) + lifetime_seconds
    payload = f"{student_id}.{expires_at}"
    return f"{payload}.{_sign(payload)}"


def verify_access_token(token: str) -> uuid.UUID:
    """Return the student id in a valid token, or raise AccessDenied."""
    if not isinstance(token, str) or token.count(".") != 2 or len(token) > 200:
        raise AccessDenied("Invalid access token.")

    student_text, expires_text, signature = token.split(".")
    expected_signature = _sign(f"{student_text}.{expires_text}")

    # compare_digest takes the same time whatever the input, so the
    # signature cannot be guessed one character at a time.
    if not hmac.compare_digest(signature, expected_signature):
        raise AccessDenied("Invalid access token.")

    try:
        student_id = uuid.UUID(student_text)
        expires_at = int(expires_text)
    except ValueError as exc:
        raise AccessDenied("Invalid access token.") from exc

    if time.time() > expires_at:
        raise AccessDenied("Access token has expired.")

    return student_id
