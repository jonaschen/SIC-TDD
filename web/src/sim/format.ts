// Number formatting for register and memory views.

export type Radix = "hex" | "dec" | "bin";

export function hex(value: number, digits: number): string {
  return value.toString(16).toUpperCase().padStart(digits, "0");
}

export function toSigned(value: number, bits: number): number {
  const sign = 2 ** (bits - 1);
  return value >= sign ? value - 2 ** bits : value;
}

export function formatValue(value: number, bits: number, radix: Radix): string {
  switch (radix) {
    case "hex":
      return hex(value, Math.ceil(bits / 4));
    case "dec":
      return String(toSigned(value, bits));
    case "bin":
      return value.toString(2).padStart(bits, "0").replace(/(.{4})(?=.)/g, "$1 ");
  }
}

/** The SIC condition code stored in the low 6 bits of SW. */
export function conditionCode(sw: number): string {
  const code = sw & 0x3f;
  return code === 0x3c ? "<" : code === 0x3d ? "=" : code === 0x3e ? ">" : "—";
}

export function printable(byte: number): string {
  return byte >= 0x20 && byte < 0x7f ? String.fromCharCode(byte) : "·";
}
