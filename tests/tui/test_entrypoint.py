import subprocess
import sys


def test_help_exits_zero():
    result = subprocess.run(
        [sys.executable, "-m", "posterm", "--help"], capture_output=True, text=True
    )
    assert result.returncode == 0
    assert "--dir" in result.stdout


def test_version():
    result = subprocess.run(
        [sys.executable, "-m", "posterm", "--version"], capture_output=True, text=True
    )
    assert result.returncode == 0
    assert "0.1.0" in result.stdout
