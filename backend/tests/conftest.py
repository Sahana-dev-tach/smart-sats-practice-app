"""
Shared test set-up.

Most API tests are about the review and practice rules, not about admin
access, so they run as an administrator: the admin check is switched off.
test_admin_review_api.py switches it back on to test the access itself.
"""

import pytest

from backend.app.api.dependencies import require_admin
from backend.app.main import app


@pytest.fixture(autouse=True)
def admin_access():
    app.dependency_overrides[require_admin] = lambda: None
    yield
    app.dependency_overrides.pop(require_admin, None)
