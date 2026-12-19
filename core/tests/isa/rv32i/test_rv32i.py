"""RV32I: encodings (from the RISC-V spec), semantics, assembler and I/O."""

import pytest

from cpusim import webmachine
from cpusim.isa import get_isa
from cpusim.isa.rv32i.assembler import DATA_BASE, assemble
from cpusim.session import Session


def word_of(source: str) -> int:
    result = assemble(source)
    assert result.ok, result.errors
    return int.from_bytes(bytes.fromhex(result.listing[-1].object_code)[:4], "little")


@pytest.mark.parametrize(
    "source, word",
    [
        ("addi x1, x0, 1", 0x00100093),
        ("add x3, x1, x2", 0x002081B3),
        ("sub x3, x1, x2", 0x402081B3),
        ("lw x5, 8(x2)", 0x00812283),
        ("sw x5, 12(x2)", 0x00512623),
        ("lui x5, 0x12345", 0x123452B7),
        ("srai x1, x2, 3", 0x40315093),
        ("ecall", 0x00000073),
        ("ebreak", 0x00100073),
        ("jalr x0, 0(x1)", 0x00008067),
        ("ret", 0x00008067),
        ("mul a0, a1, a2", 0x02C58533),
        ("addi sp, sp, -16", 0xFF010113),
        ("beq x1, x2, 8", 0x00208463),  # numeric target: absolute address 8, from address 0
        ("jal x1, 16", 0x010000EF),
    ],
)
def test_encodings_match_the_spec(source, word):
    assert word_of(source) == word


def test_decode_round_trips_every_encoding():
    isa = get_isa("rv32i")
    for source in ["addi a0, a1, -5", "sw t0, -4(sp)", "bne a0, zero, -8", "jal ra, 2048",
                   "lui a0, 0xfffff", "srli a0, a0, 31", "lbu t1, 3(a2)"]:
        inst = isa.decode_word(0x100, word_of(source))
        assert inst.mnemonic == source.split()[0]


def run(source: str, input_text: str = "", steps: int = 10_000) -> Session:
    session = Session(isa="rv32i")
    result = session.assemble(source, load=False)
    assert result.ok, result.errors
    webmachine.prepare(session, result.object_code, input_text)
    session.run(max_steps=steps)
    assert session.halted
    return session


def regs_after(body: str) -> Session:
    return run("main:\n" + body + "\n ret\n")


@pytest.mark.parametrize(
    "body, register, value",
    [
        ("li a0, -1\n srai a0, a0, 4", "a0", 0xFFFFFFFF),
        ("li a0, -1\n srli a0, a0, 28", "a0", 0xF),
        ("li a0, -1\n li a1, 1\n sltu a2, a1, a0", "a2", 1),
        ("li a0, -1\n li a1, 1\n slt a2, a1, a0", "a2", 0),
        ("li a0, 0x12345678", "a0", 0x12345678),
        ("li a0, 0x800\n", "a0", 0x800),  # needs lui + addi with a negative low part
        ("li a0, 7\n li a1, 0\n div a2, a0, a1", "a2", 0xFFFFFFFF),  # x / 0 = -1
        ("li a0, 7\n li a1, 0\n rem a2, a0, a1", "a2", 7),
        ("li a0, -7\n li a1, 2\n div a2, a0, a1", "a2", (-3) & 0xFFFFFFFF),  # rounds to zero
        ("li a0, -7\n li a1, 2\n rem a2, a0, a1", "a2", (-1) & 0xFFFFFFFF),
        ("li a0, 0x80000000\n li a1, -1\n div a2, a0, a1", "a2", 0x80000000),  # overflow
        ("li a0, -2\n li a1, 3\n mulh a2, a0, a1", "a2", 0xFFFFFFFF),
        ("li a0, 5\n addi zero, a0, 1\n mv a1, zero", "a1", 0),  # x0 stays 0
        ("li a0, 5\n not a1, a0", "a1", (~5) & 0xFFFFFFFF),
        ("li a0, 5\n neg a1, a0", "a1", (-5) & 0xFFFFFFFF),
        ("li a0, 0\n seqz a1, a0", "a1", 1),
        ("auipc a0, 1", "a0", 0x1000),
    ],
)
def test_alu_semantics(body, register, value):
    assert regs_after(body).registers.read(register) == value


def test_loads_extend_and_stores_truncate():
    session = run("""
        .data
w:      .word 0x80FF7F01
        .text
main:   la t0, w
        lb a0, 1(t0)
        lbu a1, 1(t0)
        lh a2, 2(t0)
        lhu a3, 2(t0)
        li t1, 0x1234ABCD
        sb t1, 4(t0)
        sh t1, 6(t0)
        ret
""")
    r = session.registers
    assert (r.a0, r.a1, r.a2, r.a3) == (0x7F, 0x7F, 0xFFFF80FF, 0x80FF)
    assert session.memory.peek(DATA_BASE + 4, 4) == bytes([0xCD, 0, 0xCD, 0xAB])


def test_branches_and_jalr_clear_the_low_bit():
    session = run("""
main:   li a0, -1
        li a1, 1
        li s0, 0
        bltu a1, a0, u      # unsigned: 1 < 0xFFFFFFFF
        addi s0, s0, 100
u:      blt a0, a1, s       # signed: -1 < 1
        addi s0, s0, 100
s:      la t0, f
        addi t0, t0, 1      # odd address: jalr clears bit 0
        jalr ra, 0(t0)
        j end
f:      addi s0, s0, 1
        ret
end:    li a7, 10
        ecall
""")
    assert session.registers.s0 == 1


def test_examples_run():
    isa = get_isa("rv32i")
    from importlib.resources import files

    def example(name: str) -> str:
        return (files("cpusim.isa.rv32i.examples") / f"{name}.asm").read_text()

    assert webmachine.output_text(run(example("hello"))) == "Hello, RISC-V!\n"
    sum_session = run(example("sum"))
    assert webmachine.output_text(sum_session) == "55"
    assert sum_session.memory.peek(DATA_BASE + 4, 4) == (55).to_bytes(4, "little")
    assert sum_session.state.pc == webmachine.MONITOR["rv32i"][0]  # returned with ret
    assert webmachine.output_text(run(example("copy"), "RISC\\0")) == "RISC"
    assert isa.describe()["memory"]["byteorder"] == "little"


@pytest.mark.parametrize(
    "source, message",
    [
        ("addi a0, a0, 5000", "does not fit in 12 bits"),
        ("add a0, a1", "takes 3 operand"),
        ("lw a0, label", "offset(register)"),
        ("frob a0", "Unknown instruction"),
        ("addi q0, a0, 1", "Not a register"),
        ("j nowhere", "Undefined symbol"),
        ("x: nop\nx: nop", "Duplicate symbol"),
        ("slli a0, a0, 32", "Shift amount"),
    ],
)
def test_assembler_errors(source, message):
    result = assemble(source)
    assert not result.ok and message in result.errors[0].message


def test_listing_symbols_and_object_program():
    result = assemble("""
        .equ N, 3
        .data
arr:    .word 1, 2, N
s:      .asciz "hi"
        .text
main:   la a0, arr
        li a1, N
""")
    assert result.ok, result.errors
    assert result.symbols["arr"] == DATA_BASE and result.symbols["s"] == DATA_BASE + 12
    records = result.object_code.splitlines()
    assert records[0].startswith("HRV32I ") and records[-1] == "E000000"
    assert f"T{DATA_BASE:06X}0F01000000020000000300000068690" in "".join(records)


def test_explain_shows_the_address_calculation():
    session = Session(isa="rv32i")
    result = session.assemble(".data\nv: .word 42\n.text\nmain: la t0, v\n lw a0, 0(t0)\n beq a0, a0, main\n", load=False)
    webmachine.prepare(session, result.object_code)
    session.step(2)
    info = session.isa.explain(session.state, session.state.pc)
    assert info["mnemonic"] == "lw" and info["ta"] == DATA_BASE and info["value"] == 42
    assert info["terms"][0] == {"name": "t0", "value": DATA_BASE}
    session.step()
    assert session.isa.explain(session.state, session.state.pc)["ta"] == 0
