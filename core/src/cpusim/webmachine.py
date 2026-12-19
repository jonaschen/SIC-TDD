"""
The standard machine used by the web UI and by lesson checks: an input
device (F1) and an output device (05), as in Beck's examples, plus a minimal
monitor: a ``J *`` at the top of memory whose address is put in L before the
program starts, so a program that returns to its caller (``RSUB`` in Beck's
SIC COPY, ``J @RETADR`` in the SIC/XE version) ends there and halts cleanly,
wherever it was loaded.
"""

from __future__ import annotations

from .devices import ConsoleInputDevice, ConsoleOutputDevice
from .isa import IllegalInstruction
from .session import Session

INPUT_DEVICE = 0xF1
OUTPUT_DEVICE = 0x05

# Errors that stop a program and are reported to the learner with the machine
# state: executing something that is not an instruction, or running off the
# end of memory (IndexError from Memory).
FAULTS = (IllegalInstruction, IndexError)

# Per ISA: address and machine code of the monitor's idle loop (a jump to
# itself), and the return-address register that points at it.
MONITOR = {
    "sic": (0x7FFD, bytes.fromhex("3C7FFD"), "L"),  # J 7FFD
    "sicxe": (0xFFFFC, bytes.fromhex("3F1FFFFC"), "L"),  # +J FFFFC
    "rv32i": (0xFFFC, bytes.fromhex("6F000000"), "ra"),  # jal zero, 0
}
# Initial stack pointer, for ISAs that have one (below the monitor).
STACK_TOP = {"rv32i": ("sp", 0xFFF0)}


def decode_escapes(text: str) -> str:
    r"""Let users type ``\0`` / ``\n`` / ``\xNN`` for input bytes."""
    try:
        return text.encode("latin-1", "backslashreplace").decode("unicode_escape")
    except UnicodeDecodeError:
        return text


def attach_devices(session: Session, input_text: str = "") -> None:
    keyboard = ConsoleInputDevice()
    keyboard.set_input(decode_escapes(input_text))
    session.devices.add_device(INPUT_DEVICE, keyboard)
    session.devices.add_device(OUTPUT_DEVICE, ConsoleOutputDevice())


def prepare(
    session: Session,
    object_code: str | None,
    input_text: str = "",
    load_address: int | None = None,
):
    """
    Reset ``session`` into the standard web machine and load ``object_code``
    (relocated to ``load_address`` if given). Returns the ``LoadResult``.
    """
    breakpoints = session.breakpoints
    session.reset()
    session.breakpoints = breakpoints
    attach_devices(session, input_text)
    if session.isa_id in MONITOR:
        address, code, register = MONITOR[session.isa_id]
        session.memory.write_bytes(address, code)
        session.registers.write(register, address)
    if session.isa_id in STACK_TOP:
        register, value = STACK_TOP[session.isa_id]
        session.registers.write(register, value)
    if object_code:
        return session.load_object_code(object_code, load_address)
    return None


def output_text(session: Session) -> str:
    return session.devices.get_device(OUTPUT_DEVICE).get_output()


def input_remaining(session: Session) -> int:
    return len(session.devices.get_device(INPUT_DEVICE).snapshot())
