"""
The ISA plug-in interface.

An ISA defines *what* each instruction does (decode + execute). It knows
nothing about timing: microarchitecture models (functional, pipelined, ...)
drive it and use the metadata in ``DecodedInst`` (operand registers,
instruction class) to model hazards in an ISA-independent way.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..common.registers import RegisterFile
    from ..common.trace import Trace
    from ..devices import DeviceManager
    from ..memory import Memory


class OpClass(StrEnum):
    ALU = "alu"
    LOAD = "load"
    STORE = "store"
    BRANCH = "branch"  # conditional control transfer
    JUMP = "jump"  # unconditional control transfer (incl. calls and returns)
    IO = "io"
    SYS = "sys"  # privileged / system instructions
    UNKNOWN = "unknown"  # bytes that do not decode to a known instruction


@dataclass(frozen=True, slots=True)
class DecodedInst:
    pc: int
    raw: int
    length: int  # in bytes
    mnemonic: str | None  # None if the bytes are not a known instruction
    op_class: OpClass
    fields: dict[str, int] = field(default_factory=dict)  # bit fields, for UIs
    src_regs: tuple[str, ...] = ()  # registers read (hazard detection)
    dst_regs: tuple[str, ...] = ()  # registers written
    mem_read: bool = False
    mem_write: bool = False
    privileged: bool = False


class Trap(Exception):  # noqa: N818 - "trap" is the architectural term
    """
    An architectural exception raised during decode or execute
    (e.g. a protection violation). The ISA's ``take_trap`` handles it.
    """

    def __init__(self, code: int, reason: str = ""):
        super().__init__(reason or f"trap {code}")
        self.code = code
        self.reason = reason


class IllegalInstruction(NotImplementedError):
    """Raised when execution reaches bytes that are not an implemented instruction."""


@dataclass(slots=True)
class MachineState:
    """Everything that is architecturally visible: registers, memory and devices."""

    registers: RegisterFile
    memory: Memory
    devices: DeviceManager
    pc_register: str = "PC"

    @property
    def pc(self) -> int:
        return self.registers.read(self.pc_register)

    @pc.setter
    def pc(self, value: int) -> None:
        self.registers.write(self.pc_register, value)

    def attach_trace(self, trace: Trace | None) -> None:
        self.registers.attach_trace(trace)
        self.memory.attach_trace(trace)
        self.devices.attach_trace(trace)


class ISA(ABC):
    id: str
    name: str

    @abstractmethod
    def create_state(self) -> MachineState:
        """A fresh machine in its reset state."""

    @abstractmethod
    def decode(self, state: MachineState, pc: int) -> DecodedInst:
        """
        Decode the instruction at ``pc``. Must not change state. May raise
        ``Trap`` (e.g. fetch protection). Unknown bytes decode with
        ``mnemonic=None`` rather than raising, so disassembly views never fail.
        """

    @abstractmethod
    def execute(self, state: MachineState, inst: DecodedInst) -> None:
        """
        Execute ``inst``, including the PC update. May raise ``Trap`` or
        ``IllegalInstruction``.
        """

    def take_trap(self, state: MachineState, trap: Trap) -> None:
        """Enter the trap handler. ISAs without traps let the exception propagate."""
        raise trap

    @abstractmethod
    def disassemble(self, inst: DecodedInst) -> str:
        """Human-readable form of ``inst``."""

    def is_halt(self, state: MachineState, inst: DecodedInst, pc_before: int) -> bool:
        """
        True if executing ``inst`` means the program has stopped. By default
        an instruction that jumps to itself (``J *``) is treated as a halt.
        """
        return state.pc == pc_before

    # --- Optional toolchain (assembler, loader, operand preview) ---

    def assemble(self, source: str):
        raise NotImplementedError(f"No assembler for ISA {self.id!r} yet.")

    def loader(self, state: MachineState):
        raise NotImplementedError(f"No object code loader for ISA {self.id!r} yet.")

    def explain(self, state: MachineState, pc: int) -> dict[str, Any] | None:
        """How the instruction at ``pc`` would find its operand (for UIs); None if unknown."""
        return None

    @abstractmethod
    def describe(self) -> dict[str, Any]:
        """Static metadata for UIs: registers, memory geometry, instruction formats."""
