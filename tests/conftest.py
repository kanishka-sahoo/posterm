from pathlib import Path

import pytest

from posterm.core.storage import init_workspace


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    ws = tmp_path / ".posterm"
    init_workspace(ws)
    return ws
