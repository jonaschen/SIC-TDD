import pytest

from cpusim.common.registers import RegisterFile, RegisterSpec


class Toy(RegisterFile):
    SPECS = (RegisterSpec("R0", 8), RegisterSpec("WIDE", 32))
    __slots__ = ()


def test_registers_start_at_zero_and_truncate_to_their_width():
    regs = Toy()
    assert regs.snapshot() == {"R0": 0, "WIDE": 0}
    regs.R0 = 0x1FF
    regs.WIDE = -1
    assert regs.R0 == 0xFF
    assert regs.WIDE == 0xFFFFFFFF


def test_generic_access_by_name():
    regs = Toy()
    regs.write("R0", 3)
    assert regs.read("R0") == 3
    assert Toy.names() == ["R0", "WIDE"]
    with pytest.raises(AttributeError):
        regs.read("NOPE")


def test_unknown_registers_cannot_be_created():
    regs = Toy()
    with pytest.raises(AttributeError):
        regs.NOPE = 1
