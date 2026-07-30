from __future__ import annotations

import pytest


@pytest.fixture(autouse=True, scope="session")
def explicitly_enable_test_host_fallback():
    """The CI test fixtures are trusted; production remains Docker-first."""
    patcher = pytest.MonkeyPatch()
    patcher.setenv("EXAM_SIMULATOR_ALLOW_HOST_FALLBACK", "1")
    yield
    patcher.undo()
