"""The SIC ISA plug-in."""

from __future__ import annotations

from typing import Any

from ...devices import DeviceManager
from ...memory import Memory
from ..base import ISA, DecodedInst, IllegalInstruction, MachineState, OpClass, Trap
from . import semantics
from .instruction import Instruction
from .opcodes import BY_OPCODE, INSTRUCTIONS
from .registers import Registers


class _QuietMemory:
    """Read-only view of memory that reports nothing to the trace (for previews)."""

    def __init__(self, memory: Memory):
        self._memory = memory

    def read_byte(self, address: int) -> int:
        return self._memory.peek(address, 1)[0]

    def read_bytes(self, address: int, length: int) -> bytes:
        return self._memory.peek(address, length)

    def read_word(self, address: int) -> int:
        return int.from_bytes(self._memory.peek(address, 3), "big")


# Interrupt work area: old SW/PC are saved at 0x00/0x03, new SW/PC loaded from 0x06/0x09.
SAVED_SW, SAVED_PC, NEW_SW, NEW_PC = 0x00, 0x03, 0x06, 0x09


class SIC(ISA):
    id = "sic"
    name = "SIC"
    MEMORY_SIZE = 32768
    HANDLERS = semantics.HANDLERS
    INSTRUCTIONS = INSTRUCTIONS

    def __init__(self):
        # pc -> (raw bytes, decoded instruction). Validated against memory on every
        # decode, so self-modifying code is handled correctly.
        self._decode_cache: dict[int, tuple[bytes, DecodedInst]] = {}

    def create_state(self) -> MachineState:
        return MachineState(
            registers=Registers(),
            memory=Memory(self.MEMORY_SIZE, word_size=3, byteorder="big"),
            devices=DeviceManager(),
        )

    # --- Decode ---

    def decode(self, state: MachineState, pc: int) -> DecodedInst:
        semantics.check_memory_protection(state.registers, pc)
        memory = state.memory
        cached = self._decode_cache.get(pc)
        if cached is not None:
            raw, inst = cached
            if memory.peek(pc, len(raw)) == raw:
                memory.read_bytes(pc, len(raw))  # reports the fetch to the trace
                return inst
        inst = self._decode(memory, pc)
        self._decode_cache[pc] = (memory.peek(pc, inst.length), inst)
        return inst

    def _decode(self, memory: Memory, pc: int) -> DecodedInst:
        first = memory.read_byte(pc)
        spec = BY_OPCODE.get(first)
        length = spec.format if spec else 3

        if length == 2:
            instr = Instruction(int.from_bytes(memory.read_bytes(pc, 2), "big"), format=2)
            fields = {"opcode": instr.opcode, "r1": instr.r1, "r2": instr.r2}
        else:
            instr = Instruction(memory.read_word(pc), format=3)
            fields = {"opcode": instr.opcode, "x": instr.x, "address": instr.address}

        if spec is None:
            return DecodedInst(pc, instr.word, length, None, OpClass.UNKNOWN, fields)

        reads = spec.reads + (("X",) if fields.get("x") else ())
        return DecodedInst(
            pc=pc,
            raw=instr.word,
            length=length,
            mnemonic=spec.mnemonic,
            op_class=spec.op_class,
            fields=fields,
            src_regs=reads,
            dst_regs=spec.writes,
            mem_read=spec.mem_read,
            mem_write=spec.mem_write,
            privileged=spec.privileged,
        )

    # --- Execute ---

    def execute(self, state: MachineState, inst: DecodedInst) -> None:
        regs = state.registers
        # The PC points past the instruction while it executes; jumps overwrite it.
        regs.PC = inst.pc + inst.length

        if inst.privileged and regs.mode == Registers.USER:
            raise semantics.ProtectionError(
                semantics.PRIVILEGED_INSTRUCTION, f"{inst.mnemonic} in user mode"
            )

        handler = self.HANDLERS.get(inst.mnemonic) if inst.mnemonic else None
        if handler is None:
            raise IllegalInstruction(f"Opcode {inst.fields['opcode']:02X} is not implemented.")
        handler(state, inst)

    def take_trap(self, state: MachineState, trap: Trap) -> None:
        """
        Save SW (with the interrupt code in bits 16-23) and PC, then load the
        handler's SW and PC and enter supervisor mode.
        """
        regs, memory = state.registers, state.memory
        saved_sw = (regs.SW & 0x00FFFF) | ((trap.code & 0xFF) << 16)
        memory.write_word(SAVED_SW, saved_sw)
        memory.write_word(SAVED_PC, regs.PC)
        regs.SW = memory.read_word(NEW_SW)
        regs.PC = memory.read_word(NEW_PC)
        regs.mode = Registers.SUPERVISOR

    # --- Introspection ---

    def disassemble(self, inst: DecodedInst) -> str:
        if inst.mnemonic is None:
            return f"WORD   {inst.raw:06X}"
        if inst.length == 2:
            return f"{inst.mnemonic:<6} {inst.fields['r1']}"
        if inst.mnemonic == "RSUB":
            return "RSUB"
        operand = f"{inst.fields['address']:04X}"
        if inst.fields["x"]:
            operand += ",X"
        return f"{inst.mnemonic:<6} {operand}"

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "memory": {"size": self.MEMORY_SIZE, "word_size": 3, "byteorder": "big"},
            "registers": [
                {"name": s.name, "width": s.width, "description": s.description}
                for s in Registers.SPECS
            ],
            "pc_register": "PC",
            "instructions": [
                {
                    "mnemonic": s.mnemonic,
                    "opcode": s.opcode,
                    "format": s.format,
                    "class": s.op_class.value,
                    "implemented": s.mnemonic in self.HANDLERS,
                }
                for s in self.INSTRUCTIONS
            ],
        }

    # --- Toolchain ---

    def assemble(self, source: str):
        from .assembler import assemble

        return assemble(source)

    def loader(self, state: MachineState):
        from .loader import Loader

        return Loader(state)

    def explain(self, state: MachineState, pc: int) -> dict[str, Any] | None:
        """How the instruction at ``pc`` would find its operand (no side effects)."""
        try:
            inst = self._decode_quiet(state, pc)
        except (IndexError, ValueError):
            return None
        return semantics.explain(state, inst, self.disassemble(inst))

    def _decode_quiet(self, state: MachineState, pc: int) -> DecodedInst:
        cached = self._decode_cache.get(pc)
        if cached is not None and state.memory.peek(pc, len(cached[0])) == cached[0]:
            return cached[1]
        return self._decode(_QuietMemory(state.memory), pc)
