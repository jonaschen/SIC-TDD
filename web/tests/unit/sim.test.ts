import { describe, expect, it } from "vitest";
import { conditionCode, formatValue, hex, printable, toSigned } from "../../src/sim/format";
import { addressToLine, lineToAddress } from "../../src/sim/lines";
import { applyMemory, changedRegisters, decodeBase64, writtenAddresses } from "../../src/sim/memory";
import type { ListingLine, SimEvent } from "../../src/sim/types";

const b64 = (bytes: number[]) => btoa(String.fromCharCode(...bytes));

describe("memory image", () => {
  it("replaces the image on memory_full and patches blocks otherwise", () => {
    const full = applyMemory(new Uint8Array(0), { memory_full: b64([0, 0, 0, 0]), memory_blocks: [] });
    expect([...full]).toEqual([0, 0, 0, 0]);
    const patched = applyMemory(full, { memory_blocks: [{ addr: 2, data: b64([7, 8]) }] });
    expect([...patched]).toEqual([0, 0, 7, 8]);
    expect([...full]).toEqual([0, 0, 0, 0]); // not mutated
    expect(applyMemory(full, { memory_blocks: [] })).toBe(full);
  });

  it("decodes base64", () => {
    expect([...decodeBase64(b64([255, 1]))]).toEqual([255, 1]);
  });

  it("collects written addresses and changed registers from events", () => {
    const events: SimEvent[] = [
      { kind: "mem_write", addr: 0x100c, old: "000000", new: "000005" },
      { kind: "reg_write", reg: "A", old: 0, new: 5 },
      { kind: "retire", pc: 0x1003 },
    ];
    expect([...writtenAddresses({ events })]).toEqual([0x100c, 0x100d, 0x100e]);
    expect([...changedRegisters({ events })]).toEqual(["A"]);
  });
});

describe("listing line maps", () => {
  const line = (lineno: number, address: number, mnemonic: string, object_code: string): ListingLine => ({
    lineno, address, mnemonic, object_code, label: null, operand: null, source: "", symbol_added: false, size: object_code.length / 2,
  });
  const listing = [
    line(1, 0x1000, "START", ""),
    line(2, 0x1000, "LDA", "00100C"),
    line(3, 0x1003, "J", "3C1003"),
    line(4, 0x1006, "WORD", "000005"),
  ];

  it("maps instruction addresses to lines and back, ignoring data", () => {
    expect([...addressToLine(listing)]).toEqual([[0x1000, 2], [0x1003, 3]]);
    expect(lineToAddress(listing).get(3)).toBe(0x1003);
    expect(lineToAddress(listing).has(4)).toBe(false);
  });

  it("applies the loader's relocation offset", () => {
    expect(addressToLine(listing, 0x1000).get(0x2003)).toBe(3);
    expect(lineToAddress(listing, 0x1000).get(2)).toBe(0x2000);
  });
});

describe("formatting", () => {
  it("formats values", () => {
    expect(hex(0xab, 4)).toBe("00AB");
    expect(toSigned(0xffffff, 24)).toBe(-1);
    expect(formatValue(0xffffff, 24, "dec")).toBe("-1");
    expect(formatValue(5, 8, "bin")).toBe("0000 0101");
    expect(formatValue(0x1000, 24, "hex")).toBe("001000");
  });

  it("decodes the condition code and printable bytes", () => {
    expect(conditionCode(0x3c)).toBe("<");
    expect(conditionCode(0x40 | 0x3d)).toBe("=");
    expect(conditionCode(0)).toBe("—");
    expect(printable(0x41)).toBe("A");
    expect(printable(0)).toBe("·");
  });
});
