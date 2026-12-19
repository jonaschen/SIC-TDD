from importlib.resources import files

from cpusim.compare import measure


def example(isa: str, name: str) -> str:
    return (files(f"cpusim.isa.{isa}.examples") / f"{name}.asm").read_text()


def test_copy_on_sic_and_riscv():
    sic = measure("sic", example("sic", "copy"), "HELLO\\0\\0")
    rv = measure("rv32i", example("rv32i", "copy"), "HELLO\\0")
    assert sic["ok"] and rv["ok"] and sic["finished"] and rv["finished"]
    assert sic["output"] == "HELLOEOF" and rv["output"] == "HELLO"
    # SIC touches data memory in most instructions; RISC-V only in loads and stores.
    assert sic["data_reads"] > 0 and rv["data_reads"] == 0
    assert rv["fetch_bytes"] == 4 * rv["instructions"]
    assert sic["fetch_bytes"] == 3 * sic["instructions"]


def test_errors_are_reported():
    result = measure("rv32i", "main: frob a0")
    assert not result["ok"] and "Unknown instruction" in result["errors"][0]["message"]
