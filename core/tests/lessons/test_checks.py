"""Grading of lesson exercises."""

from cpusim.lessons.checks import grade

SUM = """\
P      START  1000
       LDA    ALPHA
       ADD    BETA
       STA    TOTAL
       J      *
ALPHA  WORD   2
BETA   WORD   3
TOTAL  RESW   1
       END    P
"""

HELLO = """\
P      START  1000
       LDX    ZERO
LOOP   TD     OUTDEV
       JEQ    LOOP
       LDCH   MSG,X
       WD     OUTDEV
       TIX    LEN
       JLT    LOOP
       J      *
MSG    BYTE   C'HI'
LEN    WORD   2
ZERO   WORD   0
OUTDEV BYTE   X'05'
       END    P
"""


def results(report):
    return [(r["code"], r["ok"]) for r in report["results"]]


def test_a_passing_program():
    spec = {
        "static": [{"type": "uses_mnemonic", "mnemonic": "ADD"}],
        "runs": [
            {"checks": [{"type": "halts"}, {"type": "memory_word", "symbol": "TOTAL", "equals": 5}]},
            {
                "setup": [{"symbol": "ALPHA", "word": 10}, {"symbol": "BETA", "word": -4}],
                "checks": [{"type": "memory_word", "symbol": "TOTAL", "equals": 6},
                           {"type": "register", "register": "A", "equals": 6}],
            },
        ],
    }
    report = grade(SUM, spec)
    assert report["passed"]
    assert results(report) == [
        ("uses_mnemonic", True), ("halts", True), ("memory_word", True),
        ("memory_word", True), ("register", True),
    ]


def test_failures_carry_expected_and_actual_values():
    spec = {"runs": [{"checks": [{"type": "memory_word", "symbol": "TOTAL", "equals": 6}]}]}
    report = grade(SUM, spec)
    assert not report["passed"]
    result = report["results"][0]
    assert result["params"] == {"symbol": "TOTAL", "expected": 6, "actual": 5}


def test_negative_expectations_compare_as_24_bit():
    spec = {"runs": [{"setup": [{"symbol": "BETA", "word": -7}],
                      "checks": [{"type": "memory_word", "symbol": "TOTAL", "equals": -5}]}]}
    assert grade(SUM, spec)["passed"]


def test_static_checks():
    spec = {"static": [{"type": "uses_mnemonic", "mnemonic": "TIX"},
                       {"type": "not_uses_mnemonic", "mnemonic": "ADD"}]}
    assert results(grade(SUM, spec)) == [("uses_mnemonic", False), ("not_uses_mnemonic", False)]


def test_output_and_executed_limits():
    spec = {"runs": [{"checks": [{"type": "output", "equals": "HI"},
                                 {"type": "max_executed", "value": 5}]}]}
    report = grade(HELLO, spec)
    assert results(report) == [("output", True), ("max_executed", False)]


def test_input_is_fed_to_the_input_device():
    echo = """\
P      START 1000
LOOP   TD    IN
       JEQ   LOOP
       RD    IN
       COMP  ZERO
       JEQ   DONE
WAIT   TD    OUT
       JEQ   WAIT
       WD    OUT
       J     LOOP
DONE   J     *
IN     BYTE  X'F1'
OUT    BYTE  X'05'
ZERO   WORD  0
       END   P
"""
    spec = {"runs": [{"input": "ok\\0", "checks": [{"type": "output", "equals": "ok"}]}]}
    assert grade(echo, spec)["passed"]


def test_programs_that_do_not_halt_fail_halts():
    spec = {"runs": [{"max_steps": 50, "checks": [{"type": "halts"}]}]}
    loop = "P START 1000\nL J LOOP2\nLOOP2 J L\n END P\n"
    report = grade(loop, spec)
    assert results(report) == [("halts", False)]
    assert report["results"][0]["params"] == {"max_steps": 50}


def test_assembly_errors_fail_everything():
    report = grade(" START 0\n LDA NOPE\n END\n", {"runs": [{"checks": [{"type": "halts"}]}]})
    assert not report["passed"]
    assert results(report) == [("assembles", False)]
    assert report["errors"] == [{"line": 2, "message": "Undefined symbol: NOPE"}]


def test_memory_bytes_and_illegal_instructions():
    spec = {"runs": [{"checks": [{"type": "memory_bytes", "symbol": "MSG", "text": "HI"},
                                 {"type": "halts"}]}]}
    assert grade(HELLO, spec)["passed"]
    crash = "P START 1000\n LDA K\nK BYTE X'FF0000'\n END P\n"
    report = grade(crash, {"runs": [{"checks": [{"type": "halts"}]}]})
    assert results(report) == [("halts", False)]
    assert "illegal" in report["results"][0]["params"]


def test_results_record_their_run():
    spec = {"static": [{"type": "uses_mnemonic", "mnemonic": "ADD"}],
            "runs": [{"checks": [{"type": "halts"}]}, {"checks": [{"type": "halts"}]}]}
    runs = [r.get("run") for r in grade(SUM, spec)["results"]]
    assert runs == [None, 0, 1]


RELOC = "R START 0\nF LDA A\n ADD B\n STA T\n J *\nA WORD 2\nB WORD 3\nT RESW 1\n END F\n"


def test_static_assembly_checks():
    spec = {"static": [
        {"type": "symbol", "symbol": "T", "equals": 0x12},
        {"type": "program_length", "equals": 0x15},
        {"type": "relocatable"},
    ]}
    report = grade(RELOC, spec)
    assert report["passed"], report
    report = grade(RELOC.replace("START 0", "START 100"), spec)
    assert [r["ok"] for r in report["results"]] == [False, True, False]
    assert report["results"][0]["params"] == {"symbol": "T", "expected": "0012", "actual": "0112"}


def test_runs_can_relocate_the_program():
    spec = {"runs": [{"load_address": 0x3000, "checks": [
        {"type": "halts"}, {"type": "memory_word", "symbol": "T", "equals": 5}]}]}
    assert grade(RELOC, spec)["passed"]
    # An absolute program moved without M records reads the wrong addresses.
    assert not grade(RELOC.replace("START 0", "START 1000"), spec)["passed"]
