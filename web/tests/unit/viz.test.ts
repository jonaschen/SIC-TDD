import { describe, expect, it } from "vitest";
import type { AssemblyProcess, SimEvent } from "../../src/sim/types";
import { frameAt, frameCount } from "../../src/viz/assemblerReplay";
import { type Datapath, lit, stepFacts, wireValue } from "../../src/viz/datapath";

const ev = (kind: SimEvent["kind"], rest: Record<string, unknown>): SimEvent => ({ kind, ...rest });

describe("datapath facts", () => {
  const lda = [
    ev("reg_write", { reg: "PC", old: 0x1000, new: 0x1003 }),
    ev("mem_read", { addr: 0x1009, data: "000005" }),
    ev("reg_write", { reg: "A", old: 0, new: 5 }),
    ev("retire", { pc: 0x1000, length: 3, mnemonic: "LDA", text: "LDA 1009" }),
  ];

  it("describes the last instruction only", () => {
    const earlier = [ev("mem_write", { addr: 1, old: "00", new: "01" }), ev("retire", { pc: 0xffd, length: 3, mnemonic: "STA", text: "" })];
    const facts = stepFacts([...earlier, ...lda])!;
    expect(facts).toMatchObject({ mnemonic: "LDA", pc: 0x1000, nextPc: 0x1003, taken: false, ta: 0x1009, read: 5, write: null });
    expect(facts.regWrites).toEqual({ A: 5 });
  });

  it("detects taken jumps, indexing and traps", () => {
    const jump = stepFacts([ev("reg_write", { reg: "PC", old: 0x1006, new: 0x1000 }), ev("retire", { pc: 0x1006, length: 3, mnemonic: "JLT", text: "JLT 1000" })])!;
    expect(jump).toMatchObject({ taken: true, ta: 0x1000 });
    expect(stepFacts([ev("retire", { pc: 0, length: 3, mnemonic: "STCH", text: "STCH 2000,X" })])!.indexed).toBe(true);
    expect(stepFacts([ev("trap", { code: 4 }), ev("retire", { pc: 0, length: 0, mnemonic: null, text: "" })])).toBeNull();
    expect(stepFacts([])).toBeNull();
  });

  it("evaluates bindings", () => {
    const dp: Datapath = {
      id: "t", title: {}, width: 1, height: 1, components: [], wires: [],
      bindings: [
        { when: { retired: true }, highlight: ["fetch"] },
        { when: { taken: false }, highlight: ["inc"] },
        { when: { mnemonic: ["LDA"], mem_read: true }, highlight: ["load"] },
        { when: { reg_write: "X" }, highlight: ["x"] },
        { when: { not_mnemonic: ["LDA"] }, highlight: ["other"] },
      ],
    };
    const facts = stepFacts(lda);
    expect([...lit(dp, facts)].sort()).toEqual(["fetch", "inc", "load"]);
    expect(lit(dp, null).size).toBe(0);
    expect(wireValue("read", facts)).toBe(5);
    expect(wireValue("result", facts)).toBe(5);
    expect(wireValue("nope", facts)).toBeNull();
  });
});

describe("assembler replay", () => {
  // P START 1000 / A LDA B / RSUB / B WORD 7 / C RESW 1 / END A
  const process: AssemblyProcess = {
    pass1: [
      { line: 1, locctr: 0x1000, size: 0, symbol: "P" },
      { line: 2, locctr: 0x1000, size: 3, symbol: "A" },
      { line: 3, locctr: 0x1003, size: 3, symbol: null },
      { line: 4, locctr: 0x1006, size: 3, symbol: "B" },
      { line: 5, locctr: 0x1009, size: 3, symbol: "C" },
      { line: 6, locctr: 0x100c, size: 0, symbol: null },
    ],
    pass2: [
      { line: 1, code: "", pieces: [], modification: null, flush: false, error: null },
      { line: 2, code: "001006", pieces: [[0, 3]], modification: null, flush: false, error: null },
      { line: 3, code: "4C0000", pieces: [[0, 3]], modification: null, flush: false, error: null },
      { line: 4, code: "000007", pieces: [[0, 3]], modification: null, flush: false, error: null },
      { line: 5, code: "", pieces: [], modification: null, flush: true, error: null },
      { line: 6, code: "", pieces: [], modification: null, flush: false, error: null },
    ],
    records: ["HP     00100000000C", "T001000090010064C0000000007", "E001000"],
  };

  it("grows SYMTAB during pass 1", () => {
    expect(frameCount(process)).toBe(12);
    const f = frameAt(process, 3);
    expect(f).toMatchObject({ pass: 1, line: 4, locctr: 0x1006, newSymbol: "B" });
    expect(f.symbols).toEqual([["P", 0x1000], ["A", 0x1000], ["B", 0x1006]]);
  });

  it("builds partial T records during pass 2 and finishes with E", () => {
    const f = frameAt(process, 6 + 2); // after line 3 of pass 2
    expect(f.pass).toBe(2);
    expect(f.records).toEqual(["HP     00100000000C", "T001000060010064C0000"]);
    expect(f.currentRecord).toBe(1);
    expect(f.code.get(1)).toBe("001006"); // keyed by statement index
    expect(frameAt(process, 99).records).toEqual(process.records);
  });
});

describe("SIC/XE datapath facts", () => {
  const retire = (text: string): SimEvent[] => [{ kind: "retire", pc: 0, length: 3, mnemonic: text.split(/\s+/)[0].replace("+", ""), text }];
  it("reads the addressing mode from the disassembly", () => {
    expect(stepFacts(retire("LDB    #033(PC)"))).toMatchObject({ immediate: true, pcRelative: true, baseRelative: false });
    expect(stepFacts(retire("STCH   003(B),X"))).toMatchObject({ baseRelative: true, indexed: true, immediate: false });
    expect(stepFacts(retire("J      @02A(PC)"))).toMatchObject({ indirect: true });
  });
});
