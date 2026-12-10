"""
Admin access for uploading, reviewing and publishing papers.

There are no user accounts yet, so administrators share one secret token:
the ADMIN_TOKEN environment variable. Every admin request sends it in the
X-Admin-Token header. Without a (long enough) token on the server, every
admin endpoint is closed: it fails closed, never open.

Admin responses include answer keys, so students must never get this token.
"""

import os
import secrets

from fastapi import Header, HTTPException

ADMIN_TOKEN_ENV_VARIABLE = "ADMIN_TOKEN"
MIN_ADMIN_TOKEN_LENGTH = 32


def require_admin(x_admin_token: str | None = Header(default=None)) -> None:
    """Allow the request only if it carries the server's admin token."""
    expected = os.getenv(ADMIN_TOKEN_ENV_VARIABLE, "")

    if len(expected) < MIN_ADMIN_TOKEN_LENGTH:
        raise HTTPException(
            status_code=503,
            detail="Admin access is not configured on the server.",
        )

    # compare_digest takes the same time whatever the input, so the token
    # cannot be guessed one character at a time.
    if not x_admin_token or not secrets.compare_digest(
        x_admin_token.encode(), expected.encode()
    ):
        raise HTTPException(status_code=401, detail="A valid admin token is required.")
