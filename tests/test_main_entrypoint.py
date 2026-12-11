"""Focused checks for direct CLI validation and conservative local output."""

import subprocess
import sys
from pathlib import Path

from seishaber.ai.local import summarize

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run([sys.executable, str(ROOT / "main.py"), *args],
                          capture_output=True, text=True, cwd="/tmp")


def test_help_needs_no_database():
    result = run("--help")
    assert result.returncode == 0
    assert "--collect" in result.stdout


def test_ambiguous_ai_is_rejected():
    result = run("--ai")
    assert result.returncode == 2
    assert "requires exactly one" in result.stderr


def test_export_requires_source():
    result = run("--export")
    assert result.returncode == 2


def test_local_summary_does_not_invent_facts():
    result = summarize({"id": 12, "title": "Example release"})
    assert result["article_id"] == 12
    assert result["verification_required"] is True
    assert "ayrıntı doğrulanamadı" in result["detailed_summary"]
