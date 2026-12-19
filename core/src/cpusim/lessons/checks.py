"""
Grading of lesson exercises.

A spec has *static* checks (on the assembled program) and *runs*: each run
starts a fresh standard machine (see ``cpusim.webmachine``), loads the program
(relocated to ``load_address`` if given; symbols then refer to the relocated
addresses), applies its ``setup`` (memory writes by symbol), feeds ``input``
to the input device, runs up to ``max_steps`` instructions and evaluates its
``checks``.

Every result is ``{"code", "ok", "params", "check"}`` (plus ``"run"``, the
index of its run, for run checks); the UI turns ``code``
and ``params`` into a localized message, so no text is produced here.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .. import webmachine
from ..session import Session

Check = dict[str, Any]
Result = dict[str, Any]

DEFAULT_MAX_STEPS = 10_000
MASK = 0xFFFFFF


def grade(source: str, spec: dict[str, Any], isa: str = "sic") -> dict[str, Any]:
    session = Session(isa=isa)
    assembly = session.assemble(source, load=False)
    if not assembly.ok:
        errors = [{"line": e.line, "message": e.message} for e in assembly.errors]
        return {
            "passed": False,
            "results": [_result({"type": "assembles"}, False, count=len(errors))],
            "errors": errors,
        }

    results: list[Result] = []
    for check in spec.get("static", []):
        results.append(_static(check, assembly))

    for index, run in enumerate(spec.get("runs", [])):
        for result in _run(isa, assembly, run):
            result["run"] = index
            results.append(result)

    return {"passed": all(r["ok"] for r in results), "results": results, "errors": []}


def _static(check: Check, assembly) -> Result:
    kind = check["type"]
    if kind in ("uses_mnemonic", "not_uses_mnemonic"):
        mnemonic = check["mnemonic"].upper()
        used = mnemonic in {(line.mnemonic or "").upper() for line in assembly.listing}
        return _result(check, used == (kind == "uses_mnemonic"), mnemonic=mnemonic)
    if kind == "symbol":  # a label must be at a given address
        symbol = _symbol_name(assembly.symbols, check["symbol"]) or check["symbol"]
        actual = assembly.symbols.get(symbol)
        return _result(check, actual == check["equals"], symbol=symbol,
                       expected=f"{check['equals']:04X}",
                       actual="—" if actual is None else f"{actual:04X}")
    if kind == "program_length":
        return _result(check, assembly.length == check["equals"],
                       expected=f"{check['equals']:X}", actual=f"{assembly.length:X}")
    if kind == "relocatable":
        return _result(check, assembly.relocatable)
    raise ValueError(f"Unknown static check: {kind}")


def _run(isa: str, assembly, run: dict[str, Any]) -> list[Result]:
    # A run may use a timing model, e.g. to require a pipeline schedule without stalls.
    session = Session(
        isa=isa, microarch=run.get("microarch", "functional"), **run.get("microarch_options", {})
    )
    load = webmachine.prepare(
        session, assembly.object_code, run.get("input", ""), run.get("load_address")
    )
    offset = load.offset if load else 0
    symbols = {name: address + offset for name, address in assembly.symbols.items()}
    for item in run.get("setup", []):
        address = _address(symbols, item)
        if "word" in item:
            session.memory.write_word(address, item["word"])
        elif "byte" in item:
            session.memory.write_byte(address, item["byte"])
        elif "text" in item:
            session.memory.write_bytes(address, item["text"].encode("latin-1"))
        elif "address_of" in item:  # a pointer: the (relocated) address of another symbol
            session.memory.write_word(address, _address(symbols, {"symbol": item["address_of"]}))

    max_steps = run.get("max_steps", DEFAULT_MAX_STEPS)
    illegal = None
    try:
        outcome = session.run(max_steps=max_steps, fast=True)
        halted = outcome.reason == "halted"
    except webmachine.FAULTS as e:
        halted, illegal = False, str(e)

    context = _Context(session, symbols, halted, illegal, max_steps)
    return [_RUN_CHECKS[check["type"]](check, context) for check in run.get("checks", [])]


class _Context:
    def __init__(self, session: Session, symbols: dict[str, int], halted: bool,
                 illegal: str | None, max_steps: int):
        self.session = session
        self.symbols = symbols
        self.halted = halted
        self.illegal = illegal
        self.max_steps = max_steps


def _check_halts(check: Check, ctx: _Context) -> Result:
    if ctx.illegal:
        return _result(check, False, illegal=ctx.illegal, pc=ctx.session.state.pc)
    if ctx.halted:
        return _result(check, True)
    return _result(check, False, max_steps=ctx.max_steps)


def _check_register(check: Check, ctx: _Context) -> Result:
    actual = ctx.session.registers.read(check["register"])
    return _compare(check, actual, register=check["register"])


def _check_memory_word(check: Check, ctx: _Context) -> Result:
    actual = ctx.session.memory.read_word(_address(ctx.symbols, check))
    return _compare(check, actual, symbol=check["symbol"])


def _check_memory_bytes(check: Check, ctx: _Context) -> Result:
    expected = check["text"].encode("latin-1") if "text" in check else bytes.fromhex(check["hex"])
    actual = ctx.session.memory.peek(_address(ctx.symbols, check), len(expected))
    return _result(check, actual == expected, symbol=check["symbol"],
                   expected=expected.decode("latin-1"), actual=actual.decode("latin-1"))


def _check_output(check: Check, ctx: _Context) -> Result:
    actual = webmachine.output_text(ctx.session)
    return _result(check, actual == check["equals"], expected=check["equals"], actual=actual)


def _check_max_cycles(check: Check, ctx: _Context) -> Result:
    cycles = ctx.session.microarch.cycles
    return _result(check, cycles <= check["value"], limit=check["value"], actual=cycles)


def _check_max_cache_misses(check: Check, ctx: _Context) -> Result:
    cache = getattr(ctx.session.microarch, "cache", None)
    if cache is None:
        raise ValueError("max_cache_misses needs a run with a cache (microarch_options.cache)")
    misses = cache.counters["misses"]
    return _result(check, misses <= check["value"], limit=check["value"], actual=misses)


def _check_max_executed(check: Check, ctx: _Context) -> Result:
    executed = ctx.session.microarch.retired
    return _result(check, executed <= check["value"], limit=check["value"], actual=executed)


_RUN_CHECKS: dict[str, Callable[[Check, _Context], Result]] = {
    "halts": _check_halts,
    "register": _check_register,
    "memory_word": _check_memory_word,
    "memory_bytes": _check_memory_bytes,
    "output": _check_output,
    "max_executed": _check_max_executed,
    "max_cycles": _check_max_cycles,
    "max_cache_misses": _check_max_cache_misses,
}


def _compare(check: Check, actual: int, **params: Any) -> Result:
    expected = check["equals"]
    ok = (actual & MASK) == (expected & MASK)
    return _result(check, ok, **params, expected=expected, actual=_signed_like(actual, expected))


def _signed_like(value: int, reference: int) -> int:
    """Show a 24-bit value as negative when the expected value is negative."""
    if reference < 0 and value & 0x800000:
        return value - (1 << 24)
    return value


def _address(symbols: dict[str, int], item: dict[str, Any]) -> int:
    symbol = _symbol_name(symbols, item["symbol"])
    if symbol is None:
        raise ValueError(f"Lesson refers to unknown symbol {item['symbol']!r}")
    return symbols[symbol] + item.get("offset", 0)


def _symbol_name(symbols: dict[str, int], name: str) -> str | None:
    """SIC symbols are upper case; RISC-V labels are case-sensitive."""
    for candidate in (name, name.upper()):
        if candidate in symbols:
            return candidate
    return None


def _result(check: Check, ok: bool, **params: Any) -> Result:
    return {"code": check["type"], "ok": ok, "params": params, "check": check}
