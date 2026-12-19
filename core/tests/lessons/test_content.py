"""
Validates every lesson in content/lessons: referenced sections and programs
exist, programs assemble, exercise solutions pass their checks and starters
do not, and predict / quiz steps are well formed.
"""

from pathlib import Path

import pytest

from cpusim import webmachine
from cpusim.isa import get_isa
from cpusim.lessons.checks import grade
from cpusim.lessons.content import load_units, referenced_sections
from cpusim.session import Session

ROOT = Path(__file__).resolve().parents[3] / "content" / "lessons"
STEP_TYPES = {"read", "watch", "predict", "quiz", "exercise", "compare"}
ASSEMBLY_ANSWERS = {"symbol_address", "object_code_line", "program_length"}

UNITS = load_units(ROOT) if ROOT.exists() else []
LESSONS = [lesson for unit in UNITS for lesson in unit["lessons"]]


def assembler(isa: str):
    return get_isa(isa).assemble


def instruction_lines(source: str, isa: str = "sic") -> set[int]:
    result = assembler(isa)(source)
    assert result.ok, result.errors
    directives = {"START", "END", "WORD", "BYTE", "RESW", "RESB", "BASE", "NOBASE"}
    return {line.lineno for line in result.listing
            if line.object_code and (line.mnemonic or "").upper() not in directives
            and not (line.mnemonic or "").startswith(".")}


def test_there_are_lessons():
    assert len(LESSONS) >= 10


def test_lesson_ids_are_unique():
    ids = [lesson.id for lesson in LESSONS]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("lesson", LESSONS, ids=lambda lesson: lesson.id)
def test_lesson(lesson):
    meta = lesson.meta
    assert set(meta["title"]) >= {"zh-TW", "en"}
    zh = lesson.sections["zh-TW"]
    for section in referenced_sections(meta):
        assert section in zh, f"missing section {section!r} in zh-TW.md"

    isa = meta.get("isa", "sic")
    assemble = assembler(isa)
    for i, step in enumerate(meta["steps"]):
        where = f"step {i + 1} ({step['type']})"
        assert step["type"] in STEP_TYPES, where
        program = step.get("program", meta.get("program"))

        if step["type"] in ("watch", "predict"):
            lines = instruction_lines(lesson.program(program), isa)
            for note in step.get("notes", []):
                assert note["line"] in lines, f"{where}: note on a non-instruction line"
        if step["type"] == "predict":
            answer = step["answer"]
            kinds = answer.keys() & {"register", "symbol", "cc", "stat", *ASSEMBLY_ANSWERS}
            assert len(kinds) == 1, where
            if kinds == {"stat"}:  # answered after running the whole program on the lesson's model
                options = {**meta.get("microarch_options", {}), **step.get("microarch_options", {})}
                session = Session(isa=isa, microarch=meta.get("microarch", "functional"), **options)
                webmachine.prepare(session, assemble(lesson.program(program)).object_code)
                assert session.run(max_steps=100_000).reason == "halted", where
                assert answer["stat"] in session.microarch.stats(), where
            elif kinds <= {"register", "symbol", "cc"}:
                assert step["stop_at_line"] in lines, f"{where}: stop_at_line is not an instruction"
            else:  # answered from the assembly: the referenced thing must exist
                result = assemble(lesson.program(program))
                if "symbol_address" in answer:
                    name = answer["symbol_address"]
                    assert name in result.symbols or name.upper() in result.symbols, where
                if "object_code_line" in answer:
                    codes = {line.lineno: line.object_code for line in result.listing}
                    assert codes.get(answer["object_code_line"]), f"{where}: line has no object code"
        if step["type"] == "compare":
            from cpusim.compare import measure

            for p in step["programs"]:
                result = measure(p["isa"], lesson.program(p["file"]), p.get("input", ""))
                assert result["ok"] and result["finished"] and not result["error"], (where, result)
        if step.get("program") and step["type"] in ("read", "quiz"):
            assert assemble(lesson.program(step["program"])).ok, f"{where}: program does not assemble"
        if step["type"] == "quiz":
            assert 0 <= step["answer"] < len(step["choices"]), where
            for choice in step["choices"]:
                assert set(choice) >= {"zh-TW", "en"}, where
        if step["type"] == "exercise":
            spec = {"static": step.get("static", []), "runs": step.get("runs", [])}
            assert spec["runs"], f"{where}: an exercise needs at least one run"
            solved = grade(lesson.program(step["solution"]), spec, isa=isa)
            failed = [r for r in solved["results"] if not r["ok"]]
            assert solved["passed"], f"{where}: solution fails {failed}"
            assert not grade(lesson.program(step["starter"]), spec, isa=isa)["passed"], (
                f"{where}: the starter program already passes"
            )
