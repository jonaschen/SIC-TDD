// Mapping between source lines and machine addresses, from the assembler listing.
import type { ListingLine } from "./types";

const CODE_DIRECTIVES = new Set(["START", "END", "RESW", "RESB", "WORD", "BYTE"]);

/** True if the statement is an instruction (something the PC can point at). */
export function isInstruction(line: ListingLine): boolean {
  return line.object_code !== "" && !CODE_DIRECTIVES.has((line.mnemonic ?? "").toUpperCase());
}

/** Machine address -> source line. `offset` is the relocation applied by the loader. */
export function addressToLine(listing: ListingLine[], offset = 0): Map<number, number> {
  const map = new Map<number, number>();
  for (const line of listing) if (isInstruction(line) && line.address !== null) map.set(line.address + offset, line.lineno);
  return map;
}

export function lineToAddress(listing: ListingLine[], offset = 0): Map<number, number> {
  const map = new Map<number, number>();
  for (const line of listing) if (isInstruction(line) && line.address !== null) map.set(line.lineno, line.address + offset);
  return map;
}
