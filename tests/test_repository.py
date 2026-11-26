"""The repository holds no private data, no large files and no build output."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# built from pieces so that this file does not match itself
PATTERNS = {
    "a path of a personal machine": re.compile(r"(?:/ho" + r"me|/Us" + r"ers|/mn" + r"t)/[A-Za-z0-9_.-]+"),
    "an e-mail address": re.compile(r"[A-Za-z0-9._%+-]+@(?!example\.org|users\.noreply\.github\.com|anthropic\.com)[A-Za-z0-9.-]+\.[a-z]{2,}"),
    "a private key": re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    "a token": re.compile(r"(?:ghp_|sk-|xox[bp]-)[A-Za-z0-9]{16,}"),
    "a private address": re.compile(r"\b(?:10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+)\b"),
}
SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", "build", "dist"}


def _files() -> list[Path]:
    try:
        listed = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True,
                                text=True, check=True).stdout.split("\n")
        found = [ROOT / name for name in listed if name]
    except (OSError, subprocess.CalledProcessError):
        found = [p for p in ROOT.rglob("*") if p.is_file() and not SKIP_DIRS & set(p.relative_to(ROOT).parts)]
    return [p for p in found if p.is_file() and ".egg-info" not in p.parts]


def test_no_private_data_in_any_file():
    hits = []
    for path in _files():
        if path.name == "test_repository.py" or path.suffix in {".gz", ".png"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for what, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                hits.append(f"{path.relative_to(ROOT)}: {what}: {match.group(0)[:40]}")
    assert not hits, "\n".join(hits[:20])


def test_no_file_is_larger_than_one_megabyte():
    assert [str(p.relative_to(ROOT)) for p in _files() if p.stat().st_size > 1_000_000] == []


def test_no_environment_file_or_agent_instructions_are_kept():
    names = {p.name for p in _files()}
    assert not names & {".env", "CLAUDE.md", "AGENTS.md", "GEMINI.md"}
