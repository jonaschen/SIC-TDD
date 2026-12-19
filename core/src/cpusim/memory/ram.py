"""
Byte-addressable main memory.

Size, word size and byte order are parameters so the same class serves SIC
(32 KB, 3-byte big-endian words), SIC/XE (1 MB) and RV32I (4-byte
little-endian words). Writes (and reads made during a step) are reported to
the attached trace.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from ..common.events import MemRead, MemWrite

if TYPE_CHECKING:
    from ..common.trace import Trace


class Memory:
    # Default geometry: the SIC machine's 32,768 bytes (2^15).
    SIZE = 32768

    def __init__(
        self,
        size: int | None = None,
        word_size: int = 3,
        byteorder: Literal["big", "little"] = "big",
    ):
        self.SIZE = size if size is not None else type(self).SIZE
        self.word_size = word_size
        self.byteorder = byteorder
        self._word_mask = (1 << (8 * word_size)) - 1
        self._memory = bytearray(self.SIZE)
        self._trace: Trace | None = None

    def attach_trace(self, trace: Trace | None) -> None:
        self._trace = trace

    # --- Raw block access ---

    def _check(self, address: int, length: int) -> None:
        if not (0 <= address and address + length <= self.SIZE):
            if length == 1:
                raise IndexError(
                    f"Address {address} is out of bounds for memory size {self.SIZE}."
                )
            raise IndexError(
                f"Access of {length} bytes at address {address} would exceed memory bounds."
            )

    def read_bytes(self, address: int, length: int) -> bytes:
        self._check(address, length)
        data = bytes(self._memory[address : address + length])
        trace = self._trace
        if trace is not None and trace.active:
            trace.record(MemRead(address, data))
        return data

    def write_bytes(self, address: int, data: bytes) -> None:
        self._check(address, len(data))
        trace = self._trace
        if trace is not None and trace.active:
            # Recorded even if the value does not change: the write still happened
            # (datapath views and access counts depend on it).
            old = bytes(self._memory[address : address + len(data)])
            trace.record(MemWrite(address, old, bytes(data)))
        self._memory[address : address + len(data)] = data

    def peek(self, address: int, length: int) -> bytes:
        """Read without reporting an event (for UIs, disassemblers and loaders)."""
        self._check(address, length)
        return bytes(self._memory[address : address + length])

    def restore(self, address: int, data: bytes) -> None:
        """Write without reporting an event (used by undo)."""
        self._check(address, len(data))
        self._memory[address : address + len(data)] = data

    def clear(self) -> None:
        self._memory[:] = bytes(self.SIZE)

    # --- Byte and word access ---

    def read_byte(self, address: int) -> int:
        return self.read_bytes(address, 1)[0]

    def write_byte(self, address: int, value: int) -> None:
        """Write a single byte; values wider than 8 bits are truncated."""
        self.write_bytes(address, bytes((value & 0xFF,)))

    def read_word(self, address: int) -> int:
        """Read one machine word (``word_size`` bytes, in this memory's byte order)."""
        return int.from_bytes(self.read_bytes(address, self.word_size), self.byteorder)

    def write_word(self, address: int, value: int) -> None:
        """Write one machine word; values wider than a word are truncated."""
        data = (value & self._word_mask).to_bytes(self.word_size, self.byteorder)
        self.write_bytes(address, data)
