"""The SIC/XE ISA plug-in: formats 1-4 and the n i x b p e addressing bits."""

from __future__ import annotations

from typing import Any

from ...common.bits import to_signed
from ..base import DecodedInst, OpClass
from ..sic.isa import SIC
from ..sic.semantics import BASE_RELATIVE, DIRECT, PC_RELATIVE, SIMPLE
from . import semantics
from .opcodes import BY_OPCODE, INSTRUCTIONS, REGISTER_NAMES

ADDRESS_MASK = 0xFFFFF  # 20-bit addresses: 1 MB of memory


class SICXE(SIC):
    id = "sicxe"
    name = "SIC/XE"
    MEMORY_SIZE = 1 << 20
    HANDLERS = semantics.HANDLERS
    INSTRUCTIONS = INSTRUCTIONS

    def _decode(self, memory, pc: int) -> DecodedInst:
        first = memory.read_byte(pc)
        spec = BY_OPCODE.get(first & 0xFC)
        if spec is None:
            return DecodedInst(pc, first, 1, None, OpClass.UNKNOWN, {"opcode": first})

        if spec.format == 1:
            return self._inst(spec, pc, first, 1, {"opcode": first, "format": 1}, ())
        if spec.format == 2:
            raw = int.from_bytes(memory.read_bytes(pc, 2), "big")
            r1, r2 = raw >> 4 & 0xF, raw & 0xF
            fields = {"opcode": first, "format": 2, "r1": r1, "r2": r2}
            regs = tuple(REGISTER_NAMES[r] for r in (r1, r2) if r in REGISTER_NAMES)
            return self._inst(spec, pc, raw, 2, fields, regs)

        n, i = first >> 1 & 1, first & 1
        second = memory.read_byte(pc + 1)
        x, b, p, e = second >> 7 & 1, second >> 6 & 1, second >> 5 & 1, second >> 4 & 1
        fields = {"opcode": first & 0xFC, "n": n, "i": i, "x": x, "b": b, "p": p, "e": e,
                  "mask": ADDRESS_MASK}
        if n == 0 and i == 0:
            # SIC-compatible: a 15-bit address follows the x bit (b, p, e are address bits).
            raw = memory.read_word(pc)
            fields.update(format=3, sic=1, address=raw & 0x7FFF, mode=SIMPLE, base=DIRECT)
            length = 3
        elif e:
            raw = int.from_bytes(memory.read_bytes(pc, 4), "big")
            fields.update(format=4, address=raw & ADDRESS_MASK, mode=n << 1 | i, base=DIRECT)
            length = 4
        else:
            raw = memory.read_word(pc)
            disp = raw & 0xFFF
            if b and p:
                return DecodedInst(pc, raw, 3, None, OpClass.UNKNOWN, fields)
            base = PC_RELATIVE if p else BASE_RELATIVE if b else DIRECT
            fields.update(format=3, disp=disp, mode=n << 1 | i, base=base,
                          address=to_signed(disp, 12) if p else disp)
            length = 3
        regs = ("X",) if x else ()
        regs += ("B",) if fields["base"] == BASE_RELATIVE else ()
        return self._inst(spec, pc, raw, length, fields, regs)

    @staticmethod
    def _inst(spec, pc, raw, length, fields, extra_reads) -> DecodedInst:
        return DecodedInst(
            pc=pc, raw=raw, length=length, mnemonic=spec.mnemonic, op_class=spec.op_class,
            fields=fields, src_regs=spec.reads + extra_reads, dst_regs=spec.writes,
            mem_read=spec.mem_read, mem_write=spec.mem_write, privileged=spec.privileged,
        )

    def disassemble(self, inst: DecodedInst) -> str:
        """
        Shows how the operand is addressed rather than a symbol: ``+JSUB 01036``,
        ``LDA #3``, ``J @0003(PC)``, ``STCH 003(B),X``.
        """
        f = inst.fields
        if inst.mnemonic is None:
            return f"BYTE   {inst.raw:0{inst.length * 2}X}"
        name = ("+" if f.get("format") == 4 else "") + inst.mnemonic
        if f.get("format") == 1 or inst.mnemonic == "RSUB":
            return name
        if f.get("format") == 2:
            r1 = REGISTER_NAMES.get(f["r1"], str(f["r1"]))
            if inst.mnemonic in ("CLEAR", "TIXR"):
                return f"{name:<6} {r1}"
            if inst.mnemonic == "SVC":
                return f"{name:<6} {f['r1']}"
            if inst.mnemonic in ("SHIFTL", "SHIFTR"):
                return f"{name:<6} {r1},{f['r2'] + 1}"
            return f"{name:<6} {r1},{REGISTER_NAMES.get(f['r2'], str(f['r2']))}"
        prefix = {1: "#", 2: "@"}.get(f["mode"], "")
        if f["base"] == PC_RELATIVE:
            operand = f"{f['address']:+04X}(PC)".replace("+", "")
        elif f["base"] == BASE_RELATIVE:
            operand = f"{f['address']:03X}(B)"
        else:
            operand = f"{f['address']:0{5 if f['format'] == 4 else 4}X}"
        return f"{name:<6} {prefix}{operand}{',X' if f['x'] else ''}"

    def assemble(self, source: str):
        from .assembler import assemble

        return assemble(source)

    def describe(self) -> dict[str, Any]:
        info = super().describe()
        info["memory"]["size"] = self.MEMORY_SIZE
        return info
