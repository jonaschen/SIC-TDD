import { describe, expect, it } from "vitest";
import { judge, parseCc, parseNumber } from "../../src/lessons/answers";
import { lessonStats, loadProgress, markDone, nextLesson, saveCode } from "../../src/lessons/progress";
import type { Bundle } from "../../src/lessons/types";

describe("predict answers", () => {
  it("parses numbers", () => {
    expect(parseNumber("42")).toBe(42);
    expect(parseNumber(" -2 ")).toBe(-2);
    expect(parseNumber("0x1F")).toBe(31);
    expect(parseNumber("2006", "hex")).toBe(0x2006);
    expect(parseNumber("1a2b", "hex")).toBe(0x1a2b);
    expect(parseNumber("12ab")).toBeNull();
    expect(parseNumber("")).toBeNull();
  });

  it("parses condition codes", () => {
    expect(parseCc("<")).toBe("<");
    expect(parseCc("大於")).toBe(">");
    expect(parseCc("?")).toBeNull();
  });

  const actual = { registers: { A: 0xfffffe, PC: 0x2006 }, readWord: (s: string) => (s === "COPY" ? 5 : null), cc: "<" };

  it("judges registers, memory words and the condition code", () => {
    expect(judge({ register: "A", format: "dec" }, "-2", actual)).toEqual({ valid: true, correct: true, expected: "-2" });
    expect(judge({ register: "PC", format: "hex" }, "2006", actual).correct).toBe(true);
    expect(judge({ register: "PC", format: "hex" }, "2003", actual)).toEqual({ valid: true, correct: false, expected: "2006" });
    expect(judge({ symbol: "COPY" }, "5", actual).correct).toBe(true);
    expect(judge({ cc: true }, "=", actual)).toEqual({ valid: true, correct: false, expected: "<" });
    expect(judge({ register: "A" }, "abc", actual).valid).toBe(false);
  });
});

describe("answers about the assembly", () => {
  const actual = {
    registers: {}, readWord: () => null, cc: "",
    symbols: { BUFFER: 0x1036 }, objectCode: { 5: "00900F" }, programLength: 0x107a,
  };
  it("judges symbol addresses, object code and program length", () => {
    expect(judge({ symbol_address: "buffer" }, "1036", actual)).toEqual({ valid: true, correct: true, expected: "1036" });
    expect(judge({ object_code_line: 5 }, "00 90 0f", actual).correct).toBe(true);
    expect(judge({ object_code_line: 5 }, "00100F", actual)).toEqual({ valid: true, correct: false, expected: "00900F" });
    expect(judge({ object_code_line: 5 }, "xyz", actual).valid).toBe(false);
    expect(judge({ program_length: true }, "107A", actual).correct).toBe(true);
  });
});

describe("progress", () => {
  const bundle: Bundle = {
    units: [{ id: "u", title: {}, summary: {}, lessons: [
      { id: "a", title: {}, summary: {}, panels: null, steps: [{ type: "read", text: {} }, { type: "read", text: {} }] },
      { id: "b", title: {}, summary: {}, panels: null, steps: [{ type: "read", text: {} }] },
    ] }],
    datapaths: {},
  };

  it("tracks completed steps and saved code immutably", () => {
    const p0 = {};
    const p1 = markDone(p0, "a", 1);
    expect(p0).toEqual({});
    expect(markDone(p1, "a", 1)).toBe(p1);
    const p2 = saveCode(markDone(p1, "a", 0), "a", 1, "LDA X");
    expect(p2.a).toEqual({ done: [0, 1], code: { 1: "LDA X" } });
    expect(lessonStats(p2, "a", 2)).toEqual({ done: 2, total: 2, complete: true });
    expect(nextLesson(bundle, p2)).toBe("b");
    expect(nextLesson(bundle, {})).toBe("a");
  });

  it("survives corrupt storage", () => {
    expect(loadProgress({ getItem: () => "{oops" })).toEqual({});
  });
});
