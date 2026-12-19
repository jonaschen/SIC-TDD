# 🗺️ Roadmap

The phases, scope and exit criteria are defined in
[`docs/PLATFORM_DESIGN.md` §8](docs/PLATFORM_DESIGN.md#8-實作路線圖). This file tracks progress.

| Phase | Scope | Status |
|---|---|---|
| P0 | Core refactor: `core/` package, ISA / microarchitecture plug-ins, event trace, undo, `Session`, CI | ✅ Done |
| P1 | Complete SIC instruction set, assembler Pass 2 (H/T/E records, listing) | ✅ Done |
| P2 | Web MVP: Vite + React, Pyodide worker, editor, register / memory views, step / undo | ✅ Done |
| P3 | Lesson engine + units U1–U2 (first version for students) | ✅ Done |
| P4 | System-software visualization (assembler, loader) + simple datapath diagram | ✅ Done |
| P5 | SIC/XE: formats 1–4, `nixbpe` addressing, effective-address visualizer | ✅ Done |
| P6 | RISC-V RV32I + side-by-side comparison mode | ✅ Done |
| P7 | Multi-cycle and 5-stage pipeline, hazards, forwarding, branch predictors | ✅ Done |
| P8 | Cache hierarchy and visualization | ✅ Done |
| P9 | Superscalar / out-of-order (Tomasulo + ROB), speculation (advanced) | ⏳ |

## P0 — delivered

- Python package `cpusim` under `core/` (`pyproject.toml`, pytest, ruff, GitHub Actions on Python 3.11–3.13)
- `ISA` interface (`decode` / `execute` / `take_trap` / `disassemble` / `describe`) with a registry; SIC migrated onto it
- `DecodedInst` carries source / destination registers and an instruction class, so future pipeline models stay ISA-independent
- Single SIC opcode table shared by the decoder and the assembler's OPTAB
- Observable state: memory, register file and devices report events (`reg_write`, `mem_read`, `mem_write`, `device_io`, `trap`, `retire`) to a `Trace`
- Reverse execution: `Session.undo(n)` restores registers, memory and device state (including after traps)
- `Microarch` interface with the functional model (cycle / retired counters, CPI, halt detection for `J *`)
- `Session` facade: load, step, run (halt / breakpoint / limit), undo, JSON snapshots and event stream
- Fixed `Instruction` word-range validation (the test that had been failing)

## P1 — delivered

- All standard SIC instructions: `LDX STX LDL STL LDCH STCH STSW JSUB RSUB TIX JLT JGT MUL DIV AND OR` (plus the existing ones)
- Signed (24-bit two's complement) `COMP` / `TIX`, `MUL`, `DIV` (truncates toward zero; division by zero raises interrupt code 4)
- Fixed: `TD` / `RD` / `WD` now take the device number from the byte at the operand address (Beck semantics)
- Fixed: the condition code occupies only the low 6 bits of SW, so `COMP` no longer clears the user-mode bit and conditional jumps work in user mode
- Assembler Pass 2: object code, H/T/E records (30-byte text records, break at `RESW`/`RESB`), listing, `*` operand, signed `WORD`, `BYTE C'...'` with spaces
- `assemble()` collects all errors with line numbers instead of stopping at the first; `Session.assemble()` assembles and loads
- Beck Fig. 2.1 COPY ships as `cpusim.isa.sic.examples`; its object program matches Fig. 2.3 byte for byte and it runs end to end

## P2 — delivered

- `web/`: Vite 8 + React 19 + TypeScript 7 app; the Python core runs in Pyodide 314 (Python 3.14) inside a Web Worker
- `cpusim.api`: versioned JSON API (assemble, step, run, undo, reset, breakpoints, device input); memory is synced as changed 256-byte blocks
- CodeMirror editor with SIC highlighting, error markers, breakpoint gutter and the current-PC line
- Register view (hex / dec / bin, CC and mode, changed registers highlighted), memory hex dump (PC, written bytes, symbols, follow PC), I/O device panel, listing / SYMTAB / object code
- Run control: step, back (undo), run at 1–30 steps/s for animation or at full speed in chunks, stop; F10 / Shift+F10 / F5 / Ctrl+Enter
- Fast run mode in the core (`Session.run(fast=True)`, no undo history)
- Illegal instructions stop the run with the machine state shown, instead of failing silently
- The web machine keeps `J *` at address 0 as a minimal monitor, so programs that `RSUB` to their caller (Beck's COPY) halt cleanly
- Traditional Chinese / English UI, light and dark themes, offline support via a service worker
- CI: unit tests, build and Playwright end-to-end tests; deployment to GitHub Pages on `main`

## P3 — delivered

- Lesson format under `content/lessons/`: `units.toml`, one folder per lesson with `lesson.toml` (steps), `zh-TW.md` / `en.md` (sections `## Title {#id}`) and `.asm` programs; see [`content/README.md`](content/README.md)
- Step types: `read`, `watch` (notes attached to the PC line), `predict` (run to a line, answer a register / memory word / condition code, then execute and compare), `quiz` (multiple choice with explanation), `exercise` (starter code, hints, automatic checks)
- Exercise grading in Python (`cpusim.lessons.checks`): static checks (`uses_mnemonic`, `not_uses_mnemonic`) and runs with setup (words / bytes / text by symbol), device input and checks (`halts`, `register`, `memory_word`, `memory_bytes`, `output`, `max_executed`); results are codes + parameters, localized in the UI
- Content validation in the test suite: every lesson's references resolve, every reference solution passes its own checks, every starter fails them, and every `predict` line exists
- Build step compiles the course into `lessons.json` (Markdown rendered at build time; reference solutions are never shipped)
- Course / sandbox modes, course home with per-lesson progress and "continue", lesson pane with step navigation; panels chosen per lesson; progress and exercise code kept in `localStorage`, separate from the sandbox program
- 10 lessons: U1 (memory, fetch–execute, first program) and U2 (arithmetic, branches, `TIX` loops, arrays, characters, subroutines, I/O), Traditional Chinese text with bilingual titles

## P4 — delivered

- Assembler process record (`AssemblyResult.process()`): Pass 1 LOCCTR / size / SYMTAB insertions per line, Pass 2 object code and the T records each line went into; replayed step by step in the **assembler process** panel (LOCCTR, growing SYMTAB, object program being written)
- Relocatable programs: a program that starts at 0 gets an M record for every address field (`M<addr+1>04`)
- New loader: structured H / T / M / E handling, general M-record rule (low 4n bits of ⌈n/2⌉ bytes; sign optional), clear errors, and a `LoadStep` per record; `Session.load_object_code` returns the `LoadResult`
- API: `assemble(source, load_address)` returns `process` and `load`; `load(load_address)` relocates the current program (kept across reset); running off the end of memory is reported like an illegal instruction
- **Loader** panel: choose a load address, step through the records with explanations, the bytes each record wrote or changed are outlined in the memory view; PC line, breakpoints and symbols follow the relocation
- Declarative **datapath** diagrams (`content/datapaths/*.json`: components, wires, event bindings) and a renderer; the SIC functional model's diagram lights up the paths of the last instruction with the values on the wires
- Lesson engine: `predict` questions about the assembly (`symbol_address`, `object_code_line`, `program_length`), programs on `read` / `quiz` steps, checks `symbol`, `program_length`, `relocatable`, runs at a `load_address`
- Unit U3 (3 lessons: Pass 1, Pass 2 and the object program, loader and relocation); U1-02 now introduces the datapath

## P5 — delivered

- `sicxe` ISA (`cpusim.isa.sicxe`): formats 1–4, n i x b p e decoding, simple / immediate / indirect / SIC-compatible addressing, PC- and base-relative TA, 1 MB memory, registers B S T F, register-to-register instructions, SHIFTL/R, TIXR, 48-bit floating point (LDF/STF/ADDF/SUBF/MULF/DIVF/COMPF/FIX/FLOAT/NORM); SIO/HIO/TIO/SSK/STI are not simulated
- SIC semantics generalized: one set of handlers serves both ISAs (operand / store address helpers read the decoded addressing fields)
- SIC/XE assembler on the shared passes: `#`, `@`, `+`, `BASE` / `NOBASE`, PC-relative first then base-relative, format 4 M records; Beck Fig. 2.5 COPY assembles to Fig. 2.8 **byte for byte** and runs (also relocated)
- `WORD SYMBOL` (pointer constants, relocated with `M…06`) in both assemblers
- Monitor moved to the top of memory and L points at it, so programs that return to their caller halt wherever they are loaded
- `ISA.explain()` + API `view.next`: how the next instruction finds its operand; **effective-address panel** (bit fields, mode, TA formula, operand)
- API `set_isa`, examples per ISA; memory sync from `mem_write` events (full compare only after fast runs, undo or trace overflow)
- Web: ISA selector (sandbox program kept per ISA), XE syntax highlighting, XE registers; lessons can set `isa`
- Unit U4 (4 lessons: formats and registers, addressing modes, PC / base relative and format 4, EQU and literals)

- P5 polish: `sicxe-functional` datapath, 5-digit addresses, EQU / ORG / expressions / literals + LTORG (Beck Fig. 2.9 assembles to Fig. 2.10 byte for byte), lesson U4-04

## P6 — delivered

- `rv32i` ISA (`cpusim.isa.rv32i`) with the M extension: decoding of the R/I/S/B/U/J formats, semantics, 64 KB little-endian memory, ABI register names, `ecall` services in the RARS convention (print int / string / char, read char, exit) on the standard I/O devices, `ebreak` stops
- Two-pass assembler: `.text` (from 0) / `.data` (from 0x2000), `.word .half .byte .ascii .asciz .space .align .equ`, `%hi` / `%lo`, pseudo-instructions (`li la mv not neg seqz snez j call tail jr ret beqz bnez bgt ble …`); the same `AssemblyResult` and H/T/E object program as the SIC assemblers, so the listing, the assembler animation, the loader and lesson checks work unchanged; listing shows instructions as 32-bit words
- Monitor at 0xFFFC (`ra` points at it, `sp` = 0xFFF0): `ret` from `main` halts cleanly
- `cpusim.compare.measure` and API `compare`: instructions, code size, fetch bytes and **data** memory reads / writes per program
- Web: RISC-V in the ISA selector, RISC-V highlighting, 32 registers in two columns, effective-address panel with the format's bit layout, `rv32i-functional` single-cycle datapath (P&H style), lesson step type `compare` (side-by-side table with bars, sources, instruction mix)
- Memory writes are now traced even when the value does not change (a store is an access); register writes still are not
- Unit U5 (3 lessons: load/store and registers, the six formats and `lui`/`addi`, CISC vs RISC with SIC / SIC/XE / RISC-V side by side)
- Not done: the official `riscv-tests` rv32ui suite is not vendored; instead spec encodings and per-instruction edge cases are tested (`tests/isa/rv32i`)

## P7 — delivered

- Microarchitecture `pipe5` (`cpusim.microarch.pipeline`): a timing model of the classic 5-stage pipeline (IF ID EX MEM WB) on top of the functional model, so architectural state is identical and every ISA works (hazards come from `DecodedInst.src_regs / dst_regs / op_class`; SIC arithmetic with a memory operand behaves like a load)
- Data hazards with or without forwarding (EX/MEM and MEM/WB paths), load-use stalls; branches and jumps resolve in EX and a misprediction flushes the two wrong-path instructions (shown as flushed rows)
- Branch predictors: predict not taken, predict taken with a BTB, 1-bit, 2-bit saturating counters; per-branch table in the view
- Counters (stall cycles, forwards, branches, mispredictions, flushed), CPI; undo restores the timing exactly
- Microarchitecture options through `Session(..., **options)` and API `set_microarch` (keeps the loaded program); `view.pipeline`
- Web: microarchitecture selector, forwarding toggle and predictor choice in the sandbox; **pipeline timing diagram** panel (instruction × cycle, stalls, flushes, forwarding and branch badges, predictor table)
- Lessons: `microarch` / `microarch_options` per lesson and per step, predict answers about the whole run (`stat`), exercise check `max_cycles` on a pipelined run
- Units U6 (pipelining, forwarding, load-use and instruction scheduling, SIC in a pipeline) and U7 (control hazards, BTB, 1-bit vs 2-bit predictors)
- Not done: a separate multi-cycle model and a pipelined datapath diagram with forwarding wires (the timing diagram carries that information for now)

## P8 — delivered

- `cpusim.cache`: a data cache (size, block size, ways, LRU / FIFO, write-back + write-allocate or write-through + no-write-allocate, miss penalty); every miss is classified compulsory / capacity / conflict (3C) against a fully associative LRU shadow cache; a journal makes each step undoable
- A `cache` option for both microarchitectures: data accesses come from the step's memory events (instruction fetches are not cached; a SIC word may touch two blocks); misses add the penalty to the cycle count, and in `pipe5` hold the instruction in MEM with everything behind it (red MEM cells, `D$ ✗` badge)
- Fast runs with a cache record events and drop the undo history afterwards
- Web: **cache panel** (configuration form in the sandbox, the address in binary split into tag / index / offset, sets × ways with V / D / tag / block range, hit / miss highlighting, 3C counters, recent accesses)
- Lessons: `cache_*` statistics as predict answers, exercise check `max_cache_misses`
- Unit U8 (locality and block size, conflict misses and associativity with a padding exercise, loop interchange exercise)
- Not done: an instruction cache and multi-level hierarchies (L1 / L2); the cache is metadata only (data stays in memory), which is invisible to programs anyway

## Next session (P9: out-of-order, advanced)

- Tomasulo-style out-of-order core: reservation stations, register renaming, a reorder buffer, in-order commit; per-cycle view of the structures
- Speculation on branches with ROB flush on a misprediction; compare IPC with `pipe5`
- Unit U9 (ILP, renaming removes WAR / WAW, why the ROB keeps exceptions precise)
- Leftovers: pipelined datapath diagram; instruction cache / L2; program blocks and control sections in the SIC/XE assembler; English lesson text; SIC traced speed (~66k instr/s)

## Known items carried forward

- Lesson prose is Traditional Chinese only so far; titles, summaries and quiz choices are bilingual and `en.md` files can be added per lesson without code changes.

- M records are not generated (SIC programs are absolute); needed with SIC/XE relocation in P5.
- Measured under Pyodide (Node, Python 3.14): ~38k instructions/s traced, ~78k/s in fast mode — below the 10⁵/s target, but ample for teaching programs. Revisit if lessons need longer runs.
- GitHub Pages must be enabled once in the repository settings (Source: GitHub Actions).
