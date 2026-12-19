"""SIC/XE: Beck's COPY program, addressing modes, formats and floating point."""

import pytest

from cpusim import webmachine
from cpusim.isa.sicxe import examples, floats
from cpusim.isa.sicxe.assembler import assemble
from cpusim.session import Session

# Beck, System Software, Fig. 2.8: object program of the SIC/XE COPY (Fig. 2.5)
FIG_2_8 = """\
HCOPY  000000001077
T0000001D17202D69202D4B1010360320262900003320074B10105D3F2FEC032010
T00001D130F20160100030F200D4B10105D3E2003454F46
T0010361DB410B400B44075101000E32019332FFADB2013A00433200857C003B850
T0010531D3B2FEA1340004F0000F1B410774000E32011332FFA53C003DF2008B850
T001070073B2FEF4F000005
M00000705
M00001405
M00002705
E000000"""


def xe(source: str, input_text: str = "", load_address=None) -> Session:
    session = Session(isa="sicxe")
    result = session.assemble(source, load=False)
    assert result.ok, result.errors
    webmachine.prepare(session, result.object_code, input_text, load_address)
    return session


def test_copy_assembles_to_figure_2_8():
    result = assemble(examples.load("copy"))
    assert result.ok, result.errors
    assert result.object_code == FIG_2_8
    codes = {line.lineno: line.object_code for line in result.listing}
    assert codes[6] == "4B101036"  # +JSUB RDREC
    assert codes[34] == "57C003"  # STCH BUFFER,X (base-relative, indexed)


@pytest.mark.parametrize("load_address", [None, 0x4000])
def test_copy_runs_and_returns_to_the_monitor(load_address):
    session = xe(examples.load("copy"), "HELLO\\0WORLD\\0\\0", load_address)
    outcome = session.run(max_steps=100_000)
    assert outcome.reason == "halted"
    assert session.state.pc == webmachine.MONITOR["sicxe"][0]
    assert webmachine.output_text(session) == "HELLOWORLDEOF"


PROGRAM = """\
P        START   1000
         LDA     #5              immediate
         LDB     #TAB            B <- address of TAB
         BASE    TAB
         LDX     #3
         LDS     TAB,X           simple, PC-relative, indexed: TAB[1]
         LDT     @PTR            indirect: PTR holds the address of TAB
         ADDR    S,A             A <- A + S
         SHIFTL  A,4
         RMO     A,L
         STA     FAR             base-relative
        +LDX     #FAR            format 4
         J       *
PTR      WORD    0
TAB      WORD    7
         WORD    9
FILL     RESB    2100
FAR      RESW    1
         END     P
"""


def test_addressing_modes_and_register_instructions():
    session = xe(PROGRAM)
    # PTR WORD 0 cannot hold a symbol, so patch it with TAB's address before running.
    symbols = assemble(PROGRAM).symbols
    session.memory.write_word(symbols["PTR"], symbols["TAB"])
    assert session.run(max_steps=100).reason == "halted"
    regs = session.registers
    assert regs.S == 9 and regs.T == 7
    assert regs.A == (5 + 9) << 4 == regs.L
    assert session.memory.read_word(symbols["FAR"]) == 0xE0
    assert regs.X == symbols["FAR"]
    codes = {line.lineno: line.object_code for line in assemble(PROGRAM).listing}
    assert codes[2] == "010005"  # LDA #5: n=0 i=1, direct
    assert codes[11][2] == "4"  # STA FAR: b=1
    assert codes[12][:3] == "051"  # +LDX: e=1


def test_explain_shows_the_target_address_calculation():
    session = xe(PROGRAM)
    info = session.isa.explain(session.state, 0x1009)  # LDS TAB,X with X = 0 so far
    assert info["mode"] == "simple" and info["base"] == "pc"
    assert [t["name"] for t in info["terms"]] == ["disp", "PC", "X"]
    assert info["ta"] == assemble(PROGRAM).symbols["TAB"]
    assert info["value"] == 7


def test_assembler_errors():
    def errors(body):
        return [e.message for e in assemble(f"P START 0\n{body}\nT WORD 1\n END\n").errors]

    assert "use format 4 (+LDA)" in errors(" LDA T\n RESB 5000")[0]
    assert errors(" CLEAR Q") == ["Unknown register: Q"]
    assert errors(" +ADDR A,S") == ["ADDR has no format 4"]
    assert "format 4" in errors(" LDA #5000")[0]


def test_floats_round_trip_and_arithmetic():
    for value in (1.0, -2.5, 0.1, 1e10, 3.0):
        assert floats.decode(floats.encode(value)) == pytest.approx(value, rel=1e-10)
    assert floats.encode(0.5) == 0x400 << 36 | 1 << 35  # 0.5 = .1 (binary) x 2^0
    session = xe(" START 1000\n LDA #7\n FLOAT\n ADDF HALF\n FIX\n J *\nHALF BYTE X'400800000000'\n END\n")
    session.run(max_steps=10)
    assert session.registers.A == 7  # 7 + 0.5 truncated
    assert floats.decode(session.registers.F) == 7.5


def test_disassembly():
    session = xe(examples.load("copy"))
    texts = [session.isa.disassemble(session.isa._decode_quiet(session.state, pc))
             for pc in (0x0, 0x3, 0x6, 0x2A, 0x104E, 0x1049)]
    assert texts == ["STL    02D(PC)", "LDB    #02D(PC)", "+JSUB  01036", "J      @003(PC)",
                     "STCH   003(B),X", "COMPR  A,S"]


FIG_2_10 = """HCOPY  000000001077
T0000001D17202D69202D4B1010360320262900003320074B10105D3F2FEC032010
T00001D130F20160100030F200D4B10105D3E2003454F46
T0010361DB410B400B44075101000E32019332FFADB2013A00433200857C003B850
T0010531D3B2FEA1340004F0000F1B410774000E32011332FFA53C003DF2008B850
T001070073B2FEF4F000005
M00000705
M00001405
M00002705
E000000"""


def test_beck_fig_2_9_literals_and_equ_match_fig_2_10():
    from importlib.resources import files

    source = (files("cpusim.isa.sicxe.examples") / "literals.asm").read_text()
    result = assemble(source)
    assert result.ok, result.errors
    assert result.object_code == FIG_2_10
    assert result.symbols["MAXLEN"] == 0x1000
    session = xe(source, "LITERALS\\0\\0", load_address=0x8000)
    session.run(max_steps=100_000)
    assert webmachine.output_text(session) == "LITERALSEOF"
