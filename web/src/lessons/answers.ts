// Parsing and checking answers to "predict" steps.
import type { PredictAnswer } from "./types";


/**
 * Parse a numeric answer. Decimal by default; hexadecimal when the format is
 * "hex" or the input has a 0x prefix. Returns null if it is not a number.
 */
export function parseNumber(input: string, format: "dec" | "hex" = "dec"): number | null {
  const text = input.trim().replace(/_/g, "").replace(/\s+/g, "");
  if (!text) return null;
  const hexMatch = /^(-)?(?:0x)?([0-9a-f]+)h?$/i.exec(text);
  if (format === "hex" || /^-?0x/i.test(text)) {
    if (!hexMatch) return null;
    const value = parseInt(hexMatch[2], 16);
    return hexMatch[1] ? -value : value;
  }
  return /^-?\d+$/.test(text) ? parseInt(text, 10) : null;
}

/** Normalise a condition-code answer to "<", "=" or ">" (null if not recognised). */
export function parseCc(input: string): string | null {
  const text = input.trim();
  if (["<", "=", ">"].includes(text)) return text;
  if (/^(lt|less|小於)$/i.test(text)) return "<";
  if (/^(eq|equal|等於)$/i.test(text)) return "=";
  if (/^(gt|greater|大於)$/i.test(text)) return ">";
  return null;
}

export interface Actual {
  registers: Record<string, number>;
  readWord(symbol: string): number | null;
  cc: string;
  symbols?: Record<string, number>; // from the assembly
  objectCode?: Record<number, string>; // line -> hex
  programLength?: number;
  stats?: Record<string, number | null | undefined>; // after running to the end
  width?: number; // register width in bits (24 for SIC, 32 for RISC-V)
}

const normaliseHex = (text: string) => text.replace(/[\s_^]/g, "").replace(/^0x/i, "").toUpperCase();

export interface Verdict {
  valid: boolean; // the input could be parsed
  correct: boolean;
  expected: string; // the actual value, formatted for display
}

export function judge(answer: PredictAnswer, input: string, actual: Actual): Verdict {
  if (answer.cc) {
    const cc = parseCc(input);
    return { valid: cc !== null, correct: cc === actual.cc, expected: actual.cc };
  }
  if (answer.object_code_line !== undefined) {
    const expected = normaliseHex(actual.objectCode?.[answer.object_code_line] ?? "");
    const guess = normaliseHex(input);
    return { valid: /^[0-9A-F]+$/.test(guess), correct: guess === expected, expected };
  }
  if (answer.stat !== undefined) {
    const value = actual.stats?.[answer.stat] ?? 0;
    const guess = parseNumber(input, answer.format ?? "dec");
    return { valid: guess !== null, correct: guess === value, expected: String(value) };
  }
  if (answer.symbol_address !== undefined || answer.program_length) {
    const value = answer.program_length ? actual.programLength : (actual.symbols?.[answer.symbol_address!] ?? actual.symbols?.[answer.symbol_address!.toUpperCase()]);
    const format = answer.format ?? "hex";
    const guess = parseNumber(input, format);
    const expected = formatExpected(value ?? 0, format, 32);
    return { valid: guess !== null, correct: guess === value, expected };
  }
  const value = answer.register !== undefined ? actual.registers[answer.register] : actual.readWord(answer.symbol!);
  const width = actual.width ?? 24;
  const expected = formatExpected(value ?? 0, answer.format ?? "dec", width);
  const guess = parseNumber(input, answer.format ?? "dec");
  if (guess === null) return { valid: false, correct: false, expected };
  return { valid: true, correct: truncate(guess, width) === truncate(value ?? 0, width), expected };
}

/** The value as an unsigned number of `width` bits (negative inputs wrap like the hardware). */
const truncate = (value: number, width: number) => ((value % 2 ** width) + 2 ** width) % 2 ** width;

function formatExpected(value: number, format: "dec" | "hex", width: number): string {
  const unsigned = truncate(value, width);
  if (format === "hex") return unsigned.toString(16).toUpperCase();
  return String(unsigned >= 2 ** (width - 1) ? unsigned - 2 ** width : unsigned);
}
