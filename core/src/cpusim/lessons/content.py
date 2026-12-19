"""
Loading lesson content (``content/lessons`` in the repository).

Layout::

    content/lessons/units.toml            unit ids and titles
    content/lessons/<unit>/<lesson>/
        lesson.toml                       metadata and steps
        zh-TW.md, en.md                   prose, split into sections by
                                          headings of the form  ## Title {#id}
        *.asm                             programs referenced by steps

The web build compiles the same files into a JSON bundle; this module is
used to validate them (see tests/lessons/test_content.py).
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SECTION = re.compile(r"^##\s+(.*?)\s*\{#([\w-]+)\}\s*$", re.MULTILINE)
LANGUAGES = ("zh-TW", "en")


@dataclass
class Lesson:
    path: Path
    meta: dict[str, Any]
    sections: dict[str, dict[str, str]] = field(default_factory=dict)  # lang -> id -> markdown

    @property
    def id(self) -> str:
        return self.meta["id"]

    def program(self, name: str) -> str:
        return (self.path / name).read_text(encoding="utf-8")


def parse_sections(markdown: str) -> dict[str, str]:
    """Split markdown into ``{id: body}`` at ``## Title {#id}`` headings (title kept)."""
    sections: dict[str, str] = {}
    matches = list(SECTION.finditer(markdown))
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(markdown)
        body = markdown[match.end() : end].strip()
        sections[match.group(2)] = f"### {match.group(1)}\n\n{body}" if match.group(1) else body
    return sections


def load_lesson(path: Path) -> Lesson:
    meta = tomllib.loads((path / "lesson.toml").read_text(encoding="utf-8"))
    lesson = Lesson(path, meta)
    for lang in LANGUAGES:
        md = path / f"{lang}.md"
        if md.exists():
            lesson.sections[lang] = parse_sections(md.read_text(encoding="utf-8"))
    return lesson


def load_units(root: Path) -> list[dict[str, Any]]:
    """Units in order, each with its lessons sorted by ``order``."""
    units = tomllib.loads((root / "units.toml").read_text(encoding="utf-8"))["units"]
    for unit in units:
        unit_dir = root / unit["id"]
        lessons = [load_lesson(p.parent) for p in sorted(unit_dir.glob("*/lesson.toml"))]
        unit["lessons"] = sorted(lessons, key=lambda lesson: lesson.meta.get("order", 0))
    return units


def referenced_sections(meta: dict[str, Any]) -> list[str]:
    """Every section id a lesson's steps refer to."""
    ids: list[str] = []
    for step in meta.get("steps", []):
        for key in ("section", "explain"):
            if key in step:
                ids.append(step[key])
        ids.extend(step.get("hints", []))
        ids.extend(note["section"] for note in step.get("notes", []))
    return ids
