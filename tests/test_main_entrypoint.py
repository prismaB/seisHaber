"""Focused checks for direct CLI argument validation."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run([sys.executable, str(ROOT / "main.py"), *args],
                          capture_output=True, text=True, cwd="/tmp")


def test_help_needs_no_database():
    result = run("--help")
    assert result.returncode == 0
    assert "--collect" in result.stdout


def test_out_of_scope_ai_command_is_rejected():
    result = run("--ai", "--haber", "1")
    assert result.returncode == 2
    assert "unrecognized arguments" in result.stderr


def test_export_requires_source():
    result = run("--export")
    assert result.returncode == 2
