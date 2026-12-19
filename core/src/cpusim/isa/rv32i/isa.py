"""The RV32I ISA plug-in (with the M extension), little-endian, 64 KB of memory."""

from __future__ import annotations

from typing import Any

from ...devices import DeviceManager
from ...memory import Memory
from ..base import ISA, DecodedInst, IllegalInstruction, MachineState, OpClass
from . import encoding as enc
from .opcodes import BY_MNEMONIC, INSTRUCTIONS, Spec
from .registers import ABI_NAMES, Registers

MEMORY_SIZE = 0x10000
INPUT_DEVICE, OUTPUT_DEVICE = 0xF1, 0x05

# ecall services (a7), as in the RARS / Venus simulators
PRINT_INT, PRINT_STRING, EXIT, PRINT_CHAR, READ_CHAR, EXIT2 = 1, 4, 10, 11, 12, 93

_LOADS = {"lb": (1, True), "lh": (2, True), "lw": (4, False), "lbu": (1, False), "lhu": (2, False)}
_STORES = {"sb": 1, "sh": 2, "sw": 4}
_MASK = 0xFFFFFFFF


def _signed(v: int) -> int:
    return v - (1 << 32) if v & 0x80000000 else v


def _div(a: int, b: int) -> int:
    a, b = _signed(a), _signed(b)
    if b == 0:
        return -1
    if a == -(1 << 31) and b == -1:
        return a
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def _rem(a: int, b: int) -> int:
    sa, sb = _signed(a), _signed(b)
    if sb == 0:
        return sa
    if sa == -(1 << 31) and sb == -1:
        return 0
    return sa - _div(a, b) * sb


_ALU = {
    "add": lambda a, b: a + b,
    "sub": lambda a, b: a - b,
    "sll": lambda a, b: a << (b & 31),
    "slt": lambda a, b: int(_signed(a) < _signed(b)),
    "sltu": lambda a, b: int(a < b),
    "xor": lambda a, b: a ^ b,
    "srl": lambda a, b: a >> (b & 31),
    "sra": lambda a, b: _signed(a) >> (b & 31),
    "or": lambda a, b: a | b,
    "and": lambda a, b: a & b,
    "mul": lambda a, b: a * b,
    "mulh": lambda a, b: (_signed(a) * _signed(b)) >> 32,
    "mulhsu": lambda a, b: (_signed(a) * b) >> 32,
    "mulhu": lambda a, b: (a * b) >> 32,
    "div": _div,
    "divu": lambda a, b: a // b if b else _MASK,
    "rem": _rem,
    "remu": lambda a, b: a % b if b else a,
}
_ALU_IMM = {"addi": "add", "slti": "slt", "sltiu": "sltu", "xori": "xor", "ori": "or",
            "andi": "and", "slli": "sll", "srli": "srl", "srai": "sra"}
_BRANCH = {
    "beq": lambda a, b: a == b,
    "bne": lambda a, b: a != b,
    "blt": lambda a, b: _signed(a) < _signed(b),
    "bge": lambda a, b: _signed(a) >= _signed(b),
    "bltu": lambda a, b: a < b,
    "bgeu": lambda a, b: a >= b,
}

# Decode tables: opcode -> funct3 (-> funct7) -> spec
_TABLE: dict[tuple[int, int, int], Spec] = {}
for _spec in INSTRUCTIONS:
    _TABLE[(_spec.opcode, _spec.funct3, _spec.funct7)] = _spec


def _lookup(word: int) -> Spec | None:
    opcode, f3, f7 = word & 0x7F, (word >> 12) & 7, word >> 25
    if opcode in (0x37, 0x17, 0x6F):
        return _TABLE.get((opcode, 0, 0))
    if opcode == 0x33:
        return _TABLE.get((opcode, f3, f7))
    if opcode == 0x13 and f3 in (1, 5):
        return _TABLE.get((opcode, f3, f7))
    if opcode == 0x73:
        if word == 0x00000073:
            return BY_MNEMONIC["ecall"]
        if word == 0x00100073:
            return BY_MNEMONIC["ebreak"]
        return None
    if opcode == 0x0F:
        return BY_MNEMONIC["fence"]
    return _TABLE.get((opcode, f3, 0))


class RV32I(ISA):
    id = "rv32i"
    name = "RISC-V RV32I"
    MEMORY_SIZE = MEMORY_SIZE

    def __init__(self):
        self._decode_cache: dict[int, tuple[int, DecodedInst]] = {}

    def create_state(self) -> MachineState:
        return MachineState(
            registers=Registers(),
            memory=Memory(MEMORY_SIZE, word_size=4, byteorder="little"),
            devices=DeviceManager(),
        )

    # --- Decode ---

    def decode(self, state: MachineState, pc: int) -> DecodedInst:
        word = int.from_bytes(state.memory.read_bytes(pc, 4), "little")
        cached = self._decode_cache.get(pc)
        if cached is not None and cached[0] == word:
            return cached[1]
        inst = self.decode_word(pc, word)
        self._decode_cache[pc] = (word, inst)
        return inst

    @staticmethod
    def decode_word(pc: int, word: int) -> DecodedInst:
        spec = _lookup(word)
        rd, rs1, rs2 = (word >> 7) & 31, (word >> 15) & 31, (word >> 20) & 31
        fields = {"opcode": word & 0x7F, "rd": rd, "funct3": (word >> 12) & 7, "rs1": rs1,
                  "rs2": rs2, "funct7": word >> 25}
        if spec is None:
            return DecodedInst(pc, word, 4, None, OpClass.UNKNOWN, fields)
        fmt = spec.fmt
        imm = {"I": enc.imm_i, "S": enc.imm_s, "B": enc.imm_b, "U": enc.imm_u,
               "J": enc.imm_j}.get(fmt, lambda w: 0)(word)
        if spec.mnemonic in ("slli", "srli", "srai"):
            imm = rs2  # shamt
        fields["imm"] = imm
        reads: tuple[int, ...] = {
            "R": (rs1, rs2), "I": (rs1,), "S": (rs1, rs2), "B": (rs1, rs2), "U": (), "J": (),
        }[fmt]
        writes: tuple[int, ...] = (rd,) if fmt in ("R", "I", "U", "J") else ()
        if spec.op_class is OpClass.SYS:
            reads, writes = ((17, 10) if spec.mnemonic == "ecall" else ()), ()
        return DecodedInst(
            pc=pc,
            raw=word,
            length=4,
            mnemonic=spec.mnemonic,
            op_class=spec.op_class,
            fields=fields,
            src_regs=tuple(ABI_NAMES[r] for r in reads if r),
            dst_regs=tuple(ABI_NAMES[r] for r in writes if r),
            mem_read=spec.op_class is OpClass.LOAD,
            mem_write=spec.op_class is OpClass.STORE,
        )

    # --- Execute ---

    def execute(self, state: MachineState, inst: DecodedInst) -> None:
        regs = state.registers
        m = inst.mnemonic
        if m is None:
            raise IllegalInstruction(f"{inst.raw:08X} at {inst.pc:04X} is not an RV32I instruction")
        f = inst.fields
        x = regs.read
        rs1 = x(ABI_NAMES[f["rs1"]])
        rs2 = x(ABI_NAMES[f["rs2"]])
        imm = f["imm"]
        next_pc = (inst.pc + 4) & _MASK
        result: int | None = None

        if m in _ALU:
            result = _ALU[m](rs1, rs2)
        elif m in _ALU_IMM:
            result = _ALU[_ALU_IMM[m]](rs1, imm & _MASK)
        elif m in _LOADS:
            size, signed = _LOADS[m]
            data = state.memory.read_bytes((rs1 + imm) & _MASK, size)
            result = int.from_bytes(data, "little", signed=signed)
        elif m in _STORES:
            size = _STORES[m]
            data = (rs2 & ((1 << 8 * size) - 1)).to_bytes(size, "little")
            state.memory.write_bytes((rs1 + imm) & _MASK, data)
        elif m in _BRANCH:
            if _BRANCH[m](rs1, rs2):
                next_pc = (inst.pc + imm) & _MASK
        elif m == "lui":
            result = imm << 12
        elif m == "auipc":
            result = inst.pc + (imm << 12)
        elif m == "jal":
            result, next_pc = inst.pc + 4, (inst.pc + imm) & _MASK
        elif m == "jalr":
            result, next_pc = inst.pc + 4, (rs1 + imm) & _MASK & ~1
        elif m == "ecall":
            next_pc = self._ecall(state, inst, next_pc)
        elif m == "ebreak":
            next_pc = inst.pc  # stop here
        # fence: nothing to do in a single-hart, in-order model

        if result is not None and f["rd"]:
            regs.write(ABI_NAMES[f["rd"]], result & _MASK)
        regs.PC = next_pc

    def _ecall(self, state: MachineState, inst: DecodedInst, next_pc: int) -> int:
        regs, devices = state.registers, state.devices
        service, a0 = regs.a7, regs.a0
        if service == PRINT_INT:
            text = str(_signed(a0))
        elif service == PRINT_CHAR:
            text = chr(a0 & 0xFF)
        elif service == PRINT_STRING:
            data = bytearray()
            address = a0
            while len(data) < 4096:
                byte = state.memory.read_byte(address)
                if byte == 0:
                    break
                data.append(byte)
                address += 1
            text = data.decode("latin-1")
        elif service == READ_CHAR:
            ready = devices.test(INPUT_DEVICE)
            regs.a0 = devices.read(INPUT_DEVICE) if ready else 0xFFFFFFFF  # -1 at end of input
            return next_pc
        elif service in (EXIT, EXIT2):
            return inst.pc  # the PC stays: the program has halted
        else:
            raise IllegalInstruction(f"ecall: unknown service a7 = {service}")
        for ch in text:
            devices.write(OUTPUT_DEVICE, ord(ch))
        return next_pc

    def is_halt(self, state: MachineState, inst: DecodedInst, pc_before: int) -> bool:
        return state.pc == pc_before

    # --- Introspection ---

    def disassemble(self, inst: DecodedInst) -> str:
        m = inst.mnemonic
        if m is None:
            return f".word  0x{inst.raw:08x}"
        f = inst.fields
        rd, rs1, rs2 = ABI_NAMES[f["rd"]], ABI_NAMES[f["rs1"]], ABI_NAMES[f["rs2"]]
        imm = f["imm"]
        spec = BY_MNEMONIC[m]
        if m in ("ecall", "ebreak", "fence"):
            return m
        if spec.fmt == "R":
            ops = f"{rd}, {rs1}, {rs2}"
        elif m in _LOADS or m == "jalr":
            ops = f"{rd}, {imm}({rs1})"
        elif spec.fmt == "I":
            ops = f"{rd}, {rs1}, {imm}"
        elif spec.fmt == "S":
            ops = f"{rs2}, {imm}({rs1})"
        elif spec.fmt == "B":
            ops = f"{rs1}, {rs2}, 0x{(inst.pc + imm) & _MASK:04x}"
        elif spec.fmt == "U":
            ops = f"{rd}, 0x{imm:x}"
        else:  # J
            ops = f"{rd}, 0x{(inst.pc + imm) & _MASK:04x}"
        return f"{m:<6} {ops}"

    def explain(self, state: MachineState, pc: int) -> dict[str, Any] | None:
        """The fields of the instruction at ``pc`` and how it computes an address."""
        try:
            word = int.from_bytes(state.memory.peek(pc, 4), "little")
        except IndexError:
            return None
        inst = self.decode_word(pc, word)
        out: dict[str, Any] = {
            "pc": pc, "length": 4, "raw": f"{word:08X}", "mnemonic": inst.mnemonic,
            "text": self.disassemble(inst), "fields": dict(inst.fields),
        }
        if inst.mnemonic is None:
            return out
        spec = BY_MNEMONIC[inst.mnemonic]
        out["rv_format"] = spec.fmt
        f = inst.fields
        regs = state.registers
        rs1_name = ABI_NAMES[f["rs1"]]
        if spec.op_class in (OpClass.LOAD, OpClass.STORE) or inst.mnemonic == "jalr":
            base = regs.read(rs1_name)
            out["terms"] = [{"name": rs1_name, "value": base}, {"name": "imm", "value": f["imm"]}]
            out["ta"] = (base + f["imm"]) & _MASK & (~1 if inst.mnemonic == "jalr" else _MASK)
            if spec.op_class is OpClass.LOAD:
                size, signed = _LOADS[inst.mnemonic]
                try:
                    data = state.memory.peek(out["ta"], size)
                    out["value"] = int.from_bytes(data, "little", signed=signed) & _MASK
                    out["operand_address"] = out["ta"]
                except IndexError:
                    out["out_of_range"] = True
        elif spec.fmt in ("B", "J"):
            out["terms"] = [{"name": "PC", "value": pc}, {"name": "imm", "value": f["imm"]}]
            out["ta"] = (pc + f["imm"]) & _MASK
        return out

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "memory": {"size": MEMORY_SIZE, "word_size": 4, "byteorder": "little"},
            "registers": [
                {"name": s.name, "width": s.width, "description": s.description}
                for s in Registers.SPECS
            ],
            "pc_register": "PC",
            "instructions": [
                {"mnemonic": s.mnemonic, "opcode": s.opcode, "format": s.fmt,
                 "class": s.op_class.value, "implemented": True, "description": s.description}
                for s in INSTRUCTIONS
            ],
        }

    # --- Toolchain ---

    def assemble(self, source: str):
        from .assembler import assemble

        return assemble(source)

    def loader(self, state: MachineState):
        from ..sic.loader import Loader

        return Loader(state)
