import pytest

from cpusim.microarch import available_microarchs, get_microarch
from cpusim.session import Session


def test_functional_model_is_registered():
    assert "functional" in available_microarchs()
    with pytest.raises(KeyError):
        get_microarch("tomasulo")


def test_counters_and_cpi():
    s = Session()
    s.load_program([0x001000, 0x001000], 0x2000)
    s.registers.PC = 0x2000
    s.step(2)
    assert s.microarch.stats() == {"cycles": 2, "retired": 2, "cpi": 1.0}
    s.undo()
    assert s.microarch.stats()["retired"] == 1


def test_jump_to_self_halts():
    s = Session()
    s.load_program([0x3C2000], 0x2000)  # J 2000
    s.registers.PC = 0x2000
    result = s.microarch.step_instruction()
    assert result.halted and s.halted


def test_trap_is_reported_as_an_event():
    s = Session()
    s.memory.write_word(0x09, 0x0700)
    s.memory.write_bytes(0x2000, bytes([0xB0, 0x50]))  # SVC 5
    s.registers.PC = 0x2000
    result = s.microarch.step_instruction()
    assert result.trap is not None and result.trap.code == 5
    kinds = [e["kind"] for e in s.drain_events()]
    assert "trap" in kinds and kinds[-1] == "retire"


def test_illegal_instruction_is_still_undoable():
    s = Session()
    s.memory.write_word(0x2000, 0xFF0000)
    s.registers.PC = 0x2000
    with pytest.raises(NotImplementedError):
        s.step()
    assert s.registers.PC == 0x2003
    s.undo()
    assert s.registers.PC == 0x2000
    assert s.microarch.stats()["retired"] == 0
