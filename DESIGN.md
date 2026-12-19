# Simulator Core Design

This document describes the design of the Python core (`core/src/cpusim`) as it is
implemented. The product-level plan (UI, lessons, roadmap) lives in
[`docs/PLATFORM_DESIGN.md`](docs/PLATFORM_DESIGN.md).

## 1. Layers

```
Session ── facade for UIs, lessons and tests (run control, undo, JSON views)
   │
   ├── Microarch ── *when* things happen (cycles, stages, stalls)     microarch/
   │      │
   │      └── ISA ── *what* each instruction does (decode, execute)   isa/
   │
   └── MachineState ── registers + memory + devices, all observable    isa/base.py
          │
          └── Trace ── records events per step; reverts them on undo   common/trace.py
```

The core has no dependencies outside the Python standard library and never imports UI
code, so it runs unchanged in CPython, Pyodide (browser) and Jupyter.

## 2. ISA plug-ins (`isa/`)

`ISA` (in `isa/base.py`) is the interface every architecture implements:

| Method | Responsibility |
|---|---|
| `create_state()` | A reset `MachineState` with the ISA's register file and memory geometry |
| `decode(state, pc)` | Build a `DecodedInst`. Must not change state. Unknown bytes decode with `mnemonic=None` instead of raising, so disassembly views never fail |
| `execute(state, inst)` | Apply the instruction, including the PC update. May raise `Trap` or `IllegalInstruction` |
| `take_trap(state, trap)` | Enter the interrupt handler (default: re-raise) |
| `disassemble(inst)`, `describe()` | Text and static metadata for UIs |
| `is_halt(...)` | Program-stop convention; by default a jump to itself (`J *`) |

`DecodedInst` carries `src_regs`, `dst_regs`, `op_class`, `mem_read` / `mem_write` and
`privileged` in addition to the bit `fields`. Pipeline models will detect hazards from
these fields alone, so they work for every ISA.

ISAs are looked up by id through `isa.get_isa("sic")`.

### SIC (`isa/sic/`)

| Module | Role |
|---|---|
| `opcodes.py` | The single instruction table (mnemonic, opcode, format, class, operand registers, privilege). Both the decoder and the assembler's OPTAB are built from it |
| `registers.py` | `Registers`: A, X, L, PC, SW (24-bit), B, S, T (24-bit), F (48-bit); `mode` maps to SW bit 6 |
| `instruction.py` | `Instruction`: a raw Format 2/3 word with field accessors and range validation |
| `isa.py` | `SIC`: decode (with a decode cache validated against memory, so self-modifying code is safe), execute, interrupt entry, disassembly |
| `semantics.py` | One handler per instruction, memory protection and privileged-instruction checks |
| `loader.py` | H/T/M/E object-code loader with relocation |
| `assembler/` | Line parser, SYMTAB, OPTAB, directive handlers (Strategy pattern), Pass 1, Pass 2 (object program + listing); `assemble()` collects errors with line numbers |
| `examples/` | Example programs (Beck Fig. 2.1 COPY) |

Interrupts: SW (with the interrupt code in bits 16–23) and PC are saved at `0x00`/`0x03`,
and new SW/PC loaded from `0x06`/`0x09`. User-mode programs may not access addresses
below `0x1000` (code 2) or execute privileged instructions (code 1); `SVC n` raises code `n`.

## 3. Microarchitecture plug-ins (`microarch/`)

`Microarch` drives an ISA: `step_instruction()` advances to the next retired instruction,
`tick()` advances one clock cycle, and `undo(n)` reverts steps and restores the counters
(`cycles`, `retired`, CPI). It uses a **functional-first, timing-directed** model: the ISA's
`execute()` is the only definition of correctness, and timing models only schedule
instructions. Every model must leave exactly the same architectural state as the
functional model, which makes differential testing possible.

Implemented: `FunctionalModel`: one instruction per cycle.

## 4. Observable state, events and undo

`Memory`, `RegisterFile` and `DeviceManager` report changes to the `Trace` they are
attached to, but only while a step is open. Loading a program or editing state from a UI
therefore does not enter the undo history.

| Event | Emitted when | Reverts |
|---|---|---|
| `RegWrite(reg, old, new)` | a register changes value | yes |
| `MemWrite(addr, old, new)` | memory bytes change | yes |
| `MemRead(addr, data)` | memory is read during a step (including instruction fetch) | — |
| `DeviceIO(device, op, value)` | `test` / `read` / `write` on a device | yes, if the device supports `snapshot()` / `restore()` |
| `TrapTaken(code, reason)` | an architectural trap is taken | — |
| `Retire(pc, length, mnemonic, text)` | an instruction completes | — |

Because state components report events themselves, instruction semantics cannot bypass
tracing. `Trace.undo(state, n)` replays the events of the last `n` steps in reverse.
A step is committed even when the instruction raises, so partial effects can be undone.
`peek()` / `restore()` on memory and `restore()` on registers bypass tracing; they are
used by UIs and by undo.

The history is bounded (`max_history`, default 100,000 steps).

## 5. Memory (`memory/`)

`Memory(size, word_size, byteorder)` is byte-addressable with bounds checks. SIC uses
32 KB with 3-byte big-endian words; SIC/XE (1 MB) and RV32I (4-byte little-endian words)
use the same class with different parameters. Cache models will sit in front of it.

## 6. Session (`session.py`)

`Session(isa=..., microarch=...)` is the only API the web front end will use:
`load_program`, `load_object_code`, `step(n)`, `run(max_steps)` (stops on halt, breakpoint
or limit), `undo(n)`, `reset()`, `snapshot()`, `read_memory()`, `drain_events()` and
`describe()`. All return values are JSON-serializable, ready for the Pyodide bridge.

## 7. Web API (`api.py`)

`Api.handle(request_json) -> response_json` is what the browser calls through Pyodide.
Methods: `hello`, `assemble`, `reset`, `step`, `run`, `undo`, `view`, `set_breakpoints`,
`set_input`, `examples`, `example`, `check` (grade an exercise, §8), `load` (reload the
program at another address). `assemble` also returns the assembler's pass-by-pass
`process` and the loader's per-record `load` steps, which drive the assembler and loader
animations. Faults (illegal instruction, running off the end of memory:
`webmachine.FAULTS`) stop a run with `reason: "error"`. State-changing methods return a *view* (registers,
counters, recent events, device output, changed memory blocks); the full memory image is
only sent after a reset or load. Illegal instructions are reported as `reason: "error"`
together with the state. The web machine attaches an input device (`F1`) and an output
device (`05`), and keeps `J *` at address 0 as a minimal monitor.

## 8. Lessons (`lessons/`, `content/lessons/`)

Lessons are data, not code: TOML metadata and steps, Markdown text split into sections by
`## Title {#id}`, and `.asm` programs (format: `content/README.md`). `lessons.content`
loads and validates them; the web build compiles them into one JSON bundle with the
Markdown pre-rendered.

`lessons.checks.grade(source, spec)` assembles the learner's program, applies the static
checks, then performs each run in a fresh `Session` on the web machine (setup values poked
at symbols, device input, fast mode with a step limit) and evaluates its checks. Results
are `{code, ok, params, check, run}` so that every message is localized in the UI rather
than in Python. Grading happens in the same core that runs the program, so what the
learner sees when running is exactly what is graded.

### Assembler and loader

The assembler records what each pass did per line (`AssemblyResult.process()`): LOCCTR,
size and inserted symbol for Pass 1; object code and the `(T record, bytes)` pieces for
Pass 2. A program that starts at address 0 is relocatable: Pass 2 writes an M record for
the 16-bit address field of every instruction with an operand. The loader applies H / T /
M / E records, relocating by `load_address − start`; an M record of *n* half-bytes changes
the low 4*n* bits of ⌈*n*/2⌉ bytes, which covers SIC (04) and SIC/XE format 4 (05).

### Datapath diagrams

`content/datapaths/<isa>-<microarch>.json` describes components (box, ALU, adder, memory
with positions and an optional value such as `reg:PC`), wires (polylines with an optional
value label) and bindings `{when, highlight}`. The UI derives *step facts* from the events of
the last instruction (mnemonic, taken jump, indexed, target address, memory read / write,
register writes, device I/O) and lights every binding whose condition holds. A new
microarchitecture only needs a new JSON file.

## 9. Testing

- pytest suite under `core/tests`, mirroring `src/`; run with `cd core && pytest`.
- Property-style test: random programs run *k* steps then undo *k* steps must restore the
  exact initial registers and memory.
- CI (`.github/workflows/core.yml`) runs ruff and pytest on Python 3.11–3.14.
- `tests/lessons/test_content.py` validates the course itself: every reference solution
  passes, every starter fails, and every referenced section, file and line exists.
