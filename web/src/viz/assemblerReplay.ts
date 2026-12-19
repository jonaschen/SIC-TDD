// Rebuilds what the assembler had done after any number of steps, from the
// pass-by-pass record the core returns (AssemblyResult.process).
import type { AssemblyProcess } from "../sim/types";

export interface AssemblerFrame {
  pass: 1 | 2;
  index: number; // step within the pass
  line: number; // source line being processed
  locctr: number | null; // pass 1: LOCCTR when the line was reached
  size: number;
  symbols: [string, number][]; // SYMTAB so far, in insertion order
  newSymbol: string | null; // added by this step
  code: Map<number, string>; // pass 2: object code of the lines done so far
  records: string[]; // pass 2: the object program written so far
  currentRecord: number | null; // index in `records` that this step wrote to
}

/** Total frames: one per line in each pass. */
export const frameCount = (process: AssemblyProcess) => process.pass1.length + process.pass2.length;

export function frameAt(process: AssemblyProcess, k: number): AssemblerFrame {
  const total = frameCount(process);
  const at = Math.max(0, Math.min(k, total - 1));
  const symbols: [string, number][] = [];
  const pass1Done = Math.min(at + 1, process.pass1.length);
  for (let i = 0; i < pass1Done; i++) {
    const step = process.pass1[i];
    if (step.symbol && step.locctr !== null) symbols.push([step.symbol, step.locctr]);
  }

  if (at < process.pass1.length) {
    const step = process.pass1[at];
    return {
      pass: 1, index: at, line: step.line, locctr: step.locctr, size: step.size, symbols,
      newSymbol: step.symbol, code: new Map(), records: [], currentRecord: null,
    };
  }

  const index = at - process.pass1.length;
  const textRecords = process.records.filter((r) => r[0] === "T");
  const data: string[] = textRecords.map(() => "");
  const code = new Map<number, string>();
  const modifications: string[] = [];
  let current: number | null = null;
  for (let i = 0; i <= index; i++) {
    const step = process.pass2[i];
    if (step.code) code.set(i, step.code); // by statement index: literal-pool entries share a line
    let offset = 0;
    for (const [record, bytes] of step.pieces) {
      data[record] += step.code.slice(offset * 2, (offset + bytes) * 2);
      offset += bytes;
      if (i === index) current = record;
    }
    if (step.modification) modifications.push(step.modification);
  }
  const header = process.records[0] ?? "";
  const records = [header];
  let currentRecord: number | null = null;
  textRecords.forEach((record, i) => {
    if (!data[i]) return;
    if (i === current) currentRecord = records.length;
    records.push(`T${record.slice(1, 7)}${(data[i].length / 2).toString(16).toUpperCase().padStart(2, "0")}${data[i]}`);
  });
  records.push(...modifications);
  if (index === process.pass2.length - 1) records.push(process.records[process.records.length - 1] ?? "");

  const step = process.pass2[index];
  return {
    pass: 2, index, line: step.line, locctr: null, size: step.code.length / 2, symbols,
    newSymbol: null, code, records, currentRecord,
  };
}
