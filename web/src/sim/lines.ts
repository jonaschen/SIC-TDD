// Mapping between source lines and machine addresses, from the assembler listing.
import type { ListingLine } from "./types";

const CODE_DIRECTIVES = new Set(["START", "END", "RESW", "RESB", "WORD", "BYTE"]);

/** True if the statement is an instruction (something the PC can point at). */
export function isInstruction(line: ListingLine): boolean {
  return line.object_code !== "" && !CODE_DIRECTIVES.has((line.mnemonic ?? "").toUpperCase());
}

export function addressToLine(listing: ListingLine[]): Map<number, number> {
  const map = new Map<number, number>();
  for (const line of listing) if (isInstruction(line) && line.address !== null) map.set(line.address, line.lineno);
  return map;
}

export function lineToAddress(listing: ListingLine[]): Map<number, number> {
  const map = new Map<number, number>();
  for (const line of listing) if (isInstruction(line) && line.address !== null) map.set(line.lineno, line.address);
  return map;
}
