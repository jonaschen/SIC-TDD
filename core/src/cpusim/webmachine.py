"""
The standard machine used by the web UI and by lesson checks: an input
device (F1) and an output device (05), as in Beck's examples, plus a minimal
monitor (``J *`` at address 0) so that programs which RSUB to their caller
(L = 0) halt cleanly.
"""

from __future__ import annotations

from .devices import ConsoleInputDevice, ConsoleOutputDevice
from .session import Session

INPUT_DEVICE = 0xF1
OUTPUT_DEVICE = 0x05

# Per ISA: (address, word) of the monitor's idle loop.
MONITOR = {"sic": (0, 0x3C0000)}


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


def prepare(session: Session, object_code: str | None, input_text: str = "") -> None:
    """Reset ``session`` into the standard web machine and load ``object_code``."""
    breakpoints = session.breakpoints
    session.reset()
    session.breakpoints = breakpoints
    attach_devices(session, input_text)
    if session.isa_id in MONITOR:
        address, word = MONITOR[session.isa_id]
        session.memory.write_word(address, word)
    if object_code:
        session.load_object_code(object_code)


def output_text(session: Session) -> str:
    return session.devices.get_device(OUTPUT_DEVICE).get_output()


def input_remaining(session: Session) -> int:
    return len(session.devices.get_device(INPUT_DEVICE).snapshot())
