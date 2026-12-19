"""Expressions, EQU, ORG and literals (Beck §2.3)."""

import pytest

from cpusim.isa.sic.assembler import assemble
from cpusim.isa.sic.assembler.expressions import ExpressionError, evaluate
from cpusim.isa.sic.assembler.symtab import SymbolTable


@pytest.fixture
def symtab():
    table = SymbolTable()
    table.add_symbol("BUFFER", 0x1036)
    table.add_symbol("BUFEND", 0x2036)
    table.add_symbol("MAXLEN", 0x1000, absolute=True)
    return table


@pytest.mark.parametrize(
    "text, value, relative",
    [
        ("BUFEND-BUFFER", 0x1000, 0),  # a length: absolute
        ("BUFFER+3", 0x1039, 1),  # an address
        ("*", 0x500, 1),
        ("*-BUFFER", 0x500 - 0x1036, 0),
        ("2*MAXLEN/4", 0x800, 0),
        ("(BUFEND-BUFFER)/2+BUFFER", 0x1836, 1),
        ("-3+5", 2, 0),
    ],
)
def test_values_and_relocation_kind(symtab, text, value, relative):
    result = evaluate(text, symtab, 0x500)
    assert (result.value, result.relative) == (value, relative)


@pytest.mark.parametrize(
    "text, message",
    [
        ("BUFFER+BUFEND", "neither absolute nor a single address"),
        ("2*BUFFER", "Cannot multiply"),
        ("NOPE", "Undefined symbol"),
        ("BUFFER+", "Incomplete"),
        ("4/0", "Division by zero"),
        ("BUF$", "Invalid expression"),
    ],
)
def test_bad_expressions(symtab, text, message):
    with pytest.raises(ExpressionError, match=message):
        evaluate(text, symtab, 0)


def test_equ_defines_constants_and_aliases():
    source = """P START 1000
F LDA LEN
 STA ALIAS
 J *
BUF RESB 30
BEND EQU *
LEN WORD BEND-BUF
ALIAS EQU LEN
 END F
"""
    result = assemble(source)
    assert result.ok, result.errors
    assert result.symbols["BEND"] == 0x1027 and result.symbols["ALIAS"] == result.symbols["LEN"]
    assert result.listing[6].object_code == "00001E"  # WORD BEND-BUF = 30


def test_equ_needs_symbols_defined_before_it():
    result = assemble("P START 1000\nN EQU LATER\nLATER WORD 1\n END\n")
    assert "defined before EQU" in result.errors[0].message


def test_org_redefines_locctr_and_returns():
    # Beck's symbol-table layout: ORG back over a reserved area to name its fields.
    source = """P START 1000
F J *
STAB RESB 1100
 ORG STAB
SYMBOL RESB 6
VALUE RESW 1
FLAGS RESB 2
 ORG
NEXT WORD 7
 END F
"""
    result = assemble(source)
    assert result.ok, result.errors
    assert [result.symbols[s] for s in ("SYMBOL", "VALUE", "FLAGS")] == [0x1003, 0x1009, 0x100C]
    assert result.symbols["NEXT"] == 0x1003 + 1100
    assert result.length == 3 + 1100 + 3


def test_relocatable_sic_does_not_relocate_constants():
    source = "P START 0\nF LDA BUF\n LDX 3\nMAX EQU 50\n LDA MAX\nBUF WORD 1\n END F\n"
    records = assemble(source).object_code.splitlines()
    assert [r for r in records if r.startswith("M")] == ["M00000104"]  # only LDA BUF


def test_sic_literals_are_pooled_once_at_end():
    source = "P START 1000\nF LDA =C'EOF'\n COMP =C'EOF'\n LDCH =X'05'\n LDA =10\n J *\n END F\n"
    result = assemble(source)
    assert result.ok, result.errors
    pool = [(line.operand, line.object_code) for line in result.listing if line.label == "*"]
    assert pool == [("=C'EOF'", "454F46"), ("=X'05'", "05"), ("=10", "00000A")]
    assert result.listing[1].object_code == "00100F"  # LDA =C'EOF' -> the pool, after J *
    assert result.listing[2].object_code == "28100F"  # the same literal is not duplicated


def test_comments_after_no_operand_statements_are_not_operands():
    result = assemble("P START 1000\nF RSUB    RETURN TO CALLER\n LTORG   POOL HERE\n END F\n")
    assert result.ok and [line.operand for line in result.listing[1:3]] == [None, None]
