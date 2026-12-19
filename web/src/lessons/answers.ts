// Parsing and checking answers to "predict" steps.
import type { PredictAnswer } from "./types";

const MASK = 0xffffff;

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
}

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
  const value = answer.register !== undefined ? actual.registers[answer.register] : actual.readWord(answer.symbol!);
  const expected = formatExpected(value ?? 0, answer.format ?? "dec");
  const guess = parseNumber(input, answer.format ?? "dec");
  if (guess === null) return { valid: false, correct: false, expected };
  return { valid: true, correct: ((guess & MASK) >>> 0) === (((value ?? 0) & MASK) >>> 0), expected };
}

function formatExpected(value: number, format: "dec" | "hex"): string {
  if (format === "hex") return value.toString(16).toUpperCase();
  return String(value >= 0x800000 ? value - 0x1000000 : value);
}
