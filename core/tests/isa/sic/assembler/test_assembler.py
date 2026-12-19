"""Two-pass assembler: object program, listing and diagnostics."""

import pytest

from cpusim.devices import ConsoleInputDevice, ConsoleOutputDevice
from cpusim.isa.sic import examples
from cpusim.isa.sic.assembler import assemble
from cpusim.session import Session

# Beck, Fig. 2.3: the object program for the COPY program of Fig. 2.1.
COPY_OBJECT = """\
HCOPY  00100000107A
T0010001E1410334820390010362810303010154820613C100300102A0C103900102D
T00101E150C10364820610810334C0000454F46000003000000
T0020391E041030001030E0205D30203FD8205D2810303020575490392C205E38203F
T0020571C1010364C0000F1001000041030E02079302064509039DC20792C1036
T002073073820644C000005
E001000"""


def test_copy_program_matches_the_textbook_byte_for_byte():
    result = assemble(examples.load("copy"))
    assert result.errors == []
    assert result.object_code == COPY_OBJECT
    assert (result.program_name, result.start, result.length, result.entry) == (
        "COPY", 0x1000, 0x107A, 0x1000
    )


def test_listing_gives_address_and_object_code_per_statement():
    result = assemble(examples.load("copy"))
    by_label = {line.label: line for line in result.listing if line.label}
    assert (by_label["CLOOP"].address, by_label["CLOOP"].object_code) == (0x1003, "482039")
    assert by_label["EOF"].object_code == "454F46"
    assert by_label["BUFFER"].object_code == ""  # RESB generates no code
    stch = next(line for line in result.listing if line.mnemonic == "STCH")
    assert stch.object_code == "549039"  # indexed: x bit set
    assert result.symbols["RDREC"] == 0x2039


def test_assembled_copy_program_runs():
    s = Session()
    keyboard, printer = ConsoleInputDevice(), ConsoleOutputDevice()
    keyboard.set_input("HI\x00\x00")  # one record "HI", then an empty record (EOF)
    s.devices.add_device(0xF1, keyboard)
    s.devices.add_device(0x05, printer)
    s.load_object_code(assemble(examples.load("copy")).object_code)
    s.breakpoints.add(0)  # COPY returns to its caller (L = 0) when done
    assert s.run().reason == "breakpoint"
    assert printer.get_output() == "HIEOF"


def test_session_assemble_and_load():
    s = Session()
    result = s.assemble("P START 2000\nFIRST LDA FIVE\n J *\nFIVE WORD 5\n END FIRST\n")
    assert result.errors == []
    assert s.registers.PC == 0x2000
    assert s.run().reason == "halted"
    assert s.registers.A == 5


def test_star_refers_to_the_current_location():
    result = assemble(" START 100\nHERE J *\n END\n")
    assert result.object_code.splitlines()[1] == "T000100033C0100"


@pytest.mark.parametrize(
    "operand, code",
    [("C'A B'", "412042"), ("X'0A1B'", "0A1B"), ("C'''", None)],
)
def test_byte_constants(operand, code):
    result = assemble(f" START 0\nK BYTE {operand}\n END\n")
    if code is None:
        assert result.errors
    else:
        assert result.listing[1].object_code == code


def test_word_accepts_negative_decimal():
    result = assemble(" START 0\nK WORD -1\n END\n")
    assert result.listing[1].object_code == "FFFFFF"


def test_text_records_break_at_reserved_storage_and_after_30_bytes():
    body = "\n".join(" LDA K" for _ in range(11))
    result = assemble(f" START 0\n{body}\nGAP RESW 1\nK WORD 1\n END\n")
    lengths = [rec[7:9] for rec in result.object_code.splitlines() if rec[0] == "T"]
    assert lengths == ["1E", "03", "03"]


def test_errors_are_collected_with_line_numbers():
    source = " START 0\n LDA NOWHERE\nA WORD 1\nA WORD 2\n FOO 1\n END\n"
    result = assemble(source)
    messages = [(e.line, e.message) for e in result.errors]
    assert (2, "Undefined symbol: NOWHERE") in messages
    assert (4, "Duplicate symbol found: A") in messages
    assert (5, "Invalid operation code: FOO") in messages
    assert result.object_code == ""
    assert not result.ok


def test_result_is_json_friendly():
    import json

    json.dumps(assemble(examples.load("copy")).to_dict())


def test_process_records_both_passes():
    source = "P START 1000\nA LDA B\n RSUB\nB WORD 7\nC RESW 1\n END A\n"
    process = assemble(source).process()
    assert [(s["line"], s["locctr"], s["size"], s["symbol"]) for s in process["pass1"]] == [
        (1, 0x1000, 0, "P"), (2, 0x1000, 3, "A"), (3, 0x1003, 3, None),
        (4, 0x1006, 3, "B"), (5, 0x1009, 3, "C"), (6, 0x100C, 0, None),
    ]
    two = {s["line"]: s for s in process["pass2"]}
    assert two[2]["code"] == "001006" and two[2]["pieces"] == [[0, 3]]
    assert two[4]["pieces"] == [[0, 3]] and two[5]["flush"]
    assert process["records"] == ["HP     00100000000C", "T00100009001006" "4C0000" "000007", "E001000"]


def test_units_larger_than_a_record_are_split_into_pieces():
    process = assemble(f" START 1000\nS BYTE C'{'A' * 40}'\n END\n").process()
    assert process["pass2"][1]["pieces"] == [[0, 30], [1, 10]]
