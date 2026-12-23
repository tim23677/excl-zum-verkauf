"""Shared helpers: the shipped JavaScript engine behind a pipe, and the paths of the repository."""
import base64
import json
import shutil
import subprocess  # nosec B404 - fixed argument lists, no shell
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parent


@pytest.fixture(scope="session")
def engine():
    """engine(bytes) -> result of the import engine as a dict."""
    p = subprocess.Popen([shutil.which("node"), str(REPO / "12_SOURCE_CODE/src/tests/engine_bridge.js")], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def run(data, **options):
        p.stdin.write((json.dumps({"data": base64.b64encode(data).decode(), "options": {"rules": [], **options}}) + "\n").encode())
        p.stdin.flush()
        result = json.loads(p.stdout.readline())
        assert "crash" not in result, result["crash"]
        return result
    yield run
    p.stdin.close()
    p.wait(10)
