"""Environment smoke tests.

These guard the assumptions every later task depends on: a supported Python
version and an importable core dependency set.
"""

import os
import sys

import pytest


def test_python_version_is_supported() -> None:
    assert sys.version_info >= (3, 10), (
        f"APIAttic requires Python 3.10 or newer, found {sys.version.split()[0]}"
    )


@pytest.mark.skipif(
    os.getenv("CI") == "true",
    reason="CI installs into the runner's Python, not a virtualenv",
)
def test_running_inside_project_virtualenv() -> None:
    assert sys.prefix != sys.base_prefix, (
        "Virtual environment is not active. Run .\\.venv\\Scripts\\Activate.ps1"
    )


def test_core_dependencies_are_importable() -> None:
    import fastapi
    import httpx
    import uvicorn

    assert fastapi.__version__
    assert httpx.__version__
    assert uvicorn.__version__
