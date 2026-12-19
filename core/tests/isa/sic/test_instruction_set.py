"""The rest of the SIC instruction set (Beck, Appendix A)."""

import pytest

from cpusim.devices import ConsoleInputDevice, ConsoleOutputDevice
from cpusim.isa.base import Trap
from cpusim.session import Session

PC0 = 0x1000
DATA = 0x1100  # operand address used by most tests


@pytest.fixture
def s() -> Session:
    session = Session()
    session.registers.PC = PC0
    return session


def run_one(s: Session, word: int) -> None:
    s.memory.write_word(s.registers.PC, word)
    s.step()


def op(opcode: int, address: int = DATA, indexed: bool = False) -> int:
    return (opcode << 16) | (0x8000 if indexed else 0) | address


# --- Loads and stores ---


@pytest.mark.parametrize("opcode, reg", [(0x04, "X"), (0x08, "L")])
def test_load_register(s, opcode, reg):
    s.memory.write_word(DATA, 0x123456)
    run_one(s, op(opcode))
    assert s.registers.read(reg) == 0x123456


@pytest.mark.parametrize("opcode, reg", [(0x10, "X"), (0x14, "L"), (0xE8, "SW")])
def test_store_register(s, opcode, reg):
    s.registers.write(reg, 0x00ABCD)
    run_one(s, op(opcode))
    assert s.memory.read_word(DATA) == 0x00ABCD


def test_ldch_replaces_only_the_rightmost_byte_of_a(s):
    s.registers.A = 0x123456
    s.memory.write_byte(DATA + 2, 0x41)
    s.registers.X = 2
    run_one(s, op(0x50, indexed=True))  # LDCH DATA,X
    assert s.registers.A == 0x123441


def test_stch_stores_the_rightmost_byte_of_a(s):
    s.registers.A = 0x123441
    s.memory.write_word(DATA, 0xFFFFFF)
    run_one(s, op(0x54))
    assert s.memory.peek(DATA, 3) == bytes([0x41, 0xFF, 0xFF])


# --- Arithmetic and logic ---


@pytest.mark.parametrize(
    "opcode, a, m, expected",
    [
        (0x20, 6, 7, 42),  # MUL
        (0x20, 0xFFFFFE, 3, 0xFFFFFA),  # MUL: -2 * 3 = -6
        (0x24, 42, 5, 8),  # DIV truncates
        (0x24, 0xFFFFF9, 2, 0xFFFFFD),  # DIV: -7 / 2 = -3 (toward zero)
        (0x40, 0xF0F0F0, 0x0FF00F, 0x00F000),  # AND
        (0x44, 0xF0F0F0, 0x0FF00F, 0xFFF0FF),  # OR
    ],
)
def test_arithmetic_and_logic(s, opcode, a, m, expected):
    s.registers.A = a
    s.memory.write_word(DATA, m)
    run_one(s, op(opcode))
    assert s.registers.A == expected


def test_divide_by_zero_raises_an_arithmetic_interrupt(s):
    s.memory.write_word(0x09, 0x0800)  # interrupt handler
    s.registers.A = 5
    run_one(s, op(0x24))
    assert s.registers.PC == 0x0800
    assert (s.memory.read_word(0x00) >> 16) & 0xFF == 4
    assert s.registers.A == 5


@pytest.mark.parametrize(
    "a, m, cc",
    [(1, 2, "<"), (2, 2, "="), (3, 2, ">"), (0xFFFFFF, 1, "<")],  # last: -1 < 1 (signed)
)
def test_comp_is_a_signed_comparison(s, a, m, cc):
    s.registers.A = a
    s.memory.write_word(DATA, m)
    run_one(s, op(0x28))
    assert s.registers.SW == ord(cc)


@pytest.mark.parametrize("x, limit, cc", [(0, 5, "<"), (4, 5, "="), (5, 5, ">")])
def test_tix_increments_x_then_compares(s, x, limit, cc):
    s.registers.X = x
    s.memory.write_word(DATA, limit)
    run_one(s, op(0x2C))
    assert s.registers.X == x + 1
    assert s.registers.SW == ord(cc)


# --- Control transfer ---


@pytest.mark.parametrize(
    "opcode, cc, taken",
    [
        (0x34, ">", True), (0x34, "=", False),  # JGT
        (0x38, "<", True), (0x38, ">", False),  # JLT
        (0x30, "=", True), (0x30, "<", False),  # JEQ
    ],
)
def test_conditional_jumps(s, opcode, cc, taken):
    s.registers.SW = ord(cc)
    run_one(s, op(opcode, 0x1500))
    assert s.registers.PC == (0x1500 if taken else PC0 + 3)


def test_jsub_saves_the_return_address_in_l_and_rsub_returns(s):
    run_one(s, op(0x48, 0x1500))  # JSUB 1500
    assert (s.registers.PC, s.registers.L) == (0x1500, PC0 + 3)
    run_one(s, 0x4C0000)  # RSUB
    assert s.registers.PC == PC0 + 3


# --- I/O: the device number is the byte stored at the operand address ---


def test_td_rd_wd_take_the_device_number_from_memory(s):
    keyboard, screen = ConsoleInputDevice(), ConsoleOutputDevice()
    keyboard.set_input("Z")
    s.devices.add_device(0xF1, keyboard)
    s.devices.add_device(0x05, screen)
    s.memory.write_byte(0x1200, 0xF1)  # INPUT  BYTE X'F1'
    s.memory.write_byte(0x1201, 0x05)  # OUTPUT BYTE X'05'
    s.load_program([0xE01200, 0xD81200, 0xDC1201], PC0)  # TD INPUT / RD INPUT / WD OUTPUT
    s.step(3)
    assert screen.get_output() == "Z"
    assert s.registers.SW == ord("<")


def test_every_standard_instruction_is_implemented(s):
    info = s.isa.describe()
    missing = [i["mnemonic"] for i in info["instructions"] if not i["implemented"]]
    assert missing == []


def test_trap_is_an_exception_type():
    assert issubclass(Trap, Exception)


def test_condition_code_does_not_clobber_user_mode(s):
    """CC lives in the low 6 bits of SW; COMP must not reset the mode bit, and JEQ must
    still see '=' while in user mode."""
    s.registers.mode = s.registers.USER
    s.registers.A = 7
    s.memory.write_word(0x1100, 7)
    s.load_program([op(0x28), op(0x30, 0x1500)], PC0)  # COMP / JEQ 1500
    s.step(2)
    assert s.registers.mode == s.registers.USER
    assert s.registers.PC == 0x1500
