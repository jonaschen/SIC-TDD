"""Relocation and the step-by-step load record used by the loader animation."""

import pytest

from cpusim.isa.sic.assembler import assemble
from cpusim.isa.sic.loader import Loader, ObjectProgramError
from cpusim.session import Session

PROGRAM = """\
REL      START   0
FIRST    LDA     FIVE
         STA     COPY,X
         RSUB
FIVE     WORD    5
COPY     RESW    1
         END     FIRST
"""


def test_relocatable_programs_get_m_records_for_address_fields():
    result = assemble(PROGRAM)
    assert result.relocatable
    records = result.object_code.splitlines()
    assert records[1] == "T0000000C" + "000009" + "0C800C" + "4C0000" + "000005"
    assert [r for r in records if r[0] == "M"] == ["M00000104", "M00000404"]


def test_absolute_programs_have_no_m_records():
    result = assemble(PROGRAM.replace("START   0", "START   1000"))
    assert not result.relocatable
    assert not [r for r in result.object_code.splitlines() if r[0] == "M"]


def test_loading_elsewhere_relocates_addresses_but_keeps_the_index_bit():
    session = Session()
    load = session.load_object_code(assemble(PROGRAM).object_code, load_address=0x2000)
    assert load.offset == 0x2000
    assert session.memory.peek(0x2000, 6).hex().upper() == "002009" + "0CA00C"
    assert session.memory.peek(0x2006, 3).hex().upper() == "4C0000"  # RSUB untouched
    assert session.registers.PC == 0x2000
    m = [step for step in load.steps if step.kind == "M"]
    assert (m[1].address, m[1].before, m[1].after) == (0x2004, "800C", "A00C")


def test_relocated_program_runs():
    session = Session()
    session.load_object_code(assemble(PROGRAM).object_code, load_address=0x3000)
    session.step(2)  # LDA FIVE, STA COPY,X with X = 0
    assert session.memory.read_word(0x300C) == 5


def test_load_steps_describe_every_record():
    load = Loader(Session().state).load(assemble(PROGRAM).object_code)
    assert [step.kind for step in load.steps] == ["H", "T", "M", "M", "E"]
    header, text = load.steps[0], load.steps[1]
    assert (header.name, header.address, header.length) == ("REL", 0, 0x0F)
    assert (text.address, text.length, text.after) == (0, 12, "0000090C800C4C0000000005")
    assert load.steps[-1].pc == 0


def test_m_record_without_a_sign_adds_the_offset():
    session = Session()
    session.load_object_code("HX     000000000003\nT00000003001003\nM00000104\nE000000", 0x100)
    assert session.memory.peek(0x100, 3).hex().upper() == "001103"


def test_bad_records_are_reported():
    with pytest.raises(ObjectProgramError, match="Record 2"):
        Loader(Session().state).load("HX     000000000003\nQ123")


def test_word_can_hold_the_address_of_a_symbol():
    source = "P START 0\nF LDA @Q\n J *\nQ WORD V\nV WORD 42\n END F\n"
    sic = assemble("P START 0\nF LDA Q\n J *\nQ WORD V\nV WORD 42\n END F\n")
    assert "M00000606" in sic.object_code.splitlines()  # the pointer is relocated
    session = Session()
    session.load_object_code(sic.object_code, load_address=0x2000)
    assert session.memory.read_word(0x2006) == 0x2009
    from cpusim.isa.sicxe.assembler import assemble as assemble_xe

    xe = assemble_xe(source)
    assert xe.ok and "M00000606" in xe.object_code.splitlines()
