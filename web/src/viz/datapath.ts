// Declarative datapath diagrams: a JSON description (content/datapaths/*.json)
// says which wires and components light up for which kind of step. This module
// turns the events of the last executed instruction into "facts" and evaluates
// the bindings against them, so adding a diagram needs no code.
import type { Localized } from "../lessons/types";
import type { SimEvent } from "../sim/types";

export interface DatapathComponent {
  id: string;
  type: "reg" | "block" | "mem" | "alu" | "adder";
  x: number;
  y: number;
  w: number;
  h: number;
  label: Localized | string;
  /** What to print inside: "reg:NAME", "text" (the instruction), "ta" or "cc". */
  value?: string;
}

export interface DatapathWire {
  id: string;
  points: [number, number][];
  /** Value shown next to the wire while it is lit: "pc", "ta", "read", "write", "result", "next". */
  label?: string;
}

export interface Condition {
  retired?: boolean;
  taken?: boolean;
  indexed?: boolean;
  mem_read?: boolean;
  mem_write?: boolean;
  device?: boolean;
  mnemonic?: string[];
  not_mnemonic?: string[];
  reg_write?: string;
  writes_reg?: boolean; // any general register (RISC-V rd)
  // SIC/XE addressing, read from the disassembly
  pc_relative?: boolean;
  base_relative?: boolean;
  immediate?: boolean;
  indirect?: boolean;
}

export interface Binding {
  when: Condition;
  highlight: string[]; // wire or component ids
}

export interface Datapath {
  id: string;
  title: Localized;
  width: number;
  height: number;
  components: DatapathComponent[];
  wires: DatapathWire[];
  bindings: Binding[];
}

/** What the last instruction did, distilled from its events. */
export interface StepFacts {
  mnemonic: string;
  text: string;
  pc: number; // address of the instruction
  nextPc: number;
  taken: boolean; // control left the sequential path
  indexed: boolean;
  ta: number | null; // target address: operand address or jump target
  read: number | null; // last value read from memory (word or byte)
  write: number | null; // last value written to memory
  regWrites: Record<string, number>; // register -> new value (PC excluded)
  device: boolean;
  pcRelative: boolean;
  baseRelative: boolean;
  immediate: boolean;
  indirect: boolean;
}

const bytesValue = (hex: unknown) => (typeof hex === "string" && hex ? parseInt(hex, 16) : null);

/** Facts for the most recent retired instruction in `events`, or null if there is none. */
export function stepFacts(events: SimEvent[]): StepFacts | null {
  const last = events.findLastIndex((e) => e.kind === "retire");
  if (last < 0) return null;
  const retire = events[last];
  if (!retire.mnemonic) return null; // a trap, not an instruction
  let first = last - 1;
  while (first >= 0 && events[first].kind !== "retire") first--;
  const own = events.slice(first + 1, last);

  const pc = retire.pc as number;
  const length = retire.length as number;
  const text = String(retire.text ?? "");
  let nextPc = pc + length;
  const regWrites: Record<string, number> = {};
  let ta: number | null = null;
  let read: number | null = null;
  let write: number | null = null;
  let device = false;
  let fetching = true;
  for (const e of own) {
    // The reads at the PC before anything else are the instruction fetch, not an operand.
    if (fetching && e.kind === "mem_read" && e.addr === pc) continue;
    fetching = false;
    if (e.kind === "reg_write" && e.reg === "PC") nextPc = e.new as number;
    else if (e.kind === "reg_write") regWrites[e.reg as string] = e.new as number;
    else if (e.kind === "mem_read") [ta, read] = [e.addr as number, bytesValue(e.data)];
    else if (e.kind === "mem_write") [ta, write] = [e.addr as number, bytesValue(e.new)];
    else if (e.kind === "device_io") device = true;
  }
  const taken = nextPc !== pc + length;
  if (taken && ta === null) ta = nextPc;
  return {
    mnemonic: String(retire.mnemonic).toUpperCase(),
    text,
    pc,
    nextPc,
    taken,
    indexed: /,\s*X\s*$/i.test(text),
    ta,
    read,
    write,
    regWrites,
    device,
    pcRelative: /\(PC\)/i.test(text),
    baseRelative: /\(B\)/i.test(text),
    immediate: /^\+?\w+\s+#/.test(text),
    indirect: /^\+?\w+\s+@/.test(text),
  };
}

export function matches(when: Condition, facts: StepFacts): boolean {
  if (when.retired !== undefined && !when.retired) return false;
  if (when.taken !== undefined && when.taken !== facts.taken) return false;
  if (when.indexed !== undefined && when.indexed !== facts.indexed) return false;
  if (when.mem_read !== undefined && when.mem_read !== (facts.read !== null)) return false;
  if (when.mem_write !== undefined && when.mem_write !== (facts.write !== null)) return false;
  if (when.device !== undefined && when.device !== facts.device) return false;
  if (when.mnemonic && !when.mnemonic.includes(facts.mnemonic)) return false;
  if (when.not_mnemonic && when.not_mnemonic.includes(facts.mnemonic)) return false;
  if (when.reg_write !== undefined && !(when.reg_write in facts.regWrites)) return false;
  if (when.writes_reg !== undefined && when.writes_reg !== Object.keys(facts.regWrites).length > 0) return false;
  if (when.pc_relative !== undefined && when.pc_relative !== facts.pcRelative) return false;
  if (when.base_relative !== undefined && when.base_relative !== facts.baseRelative) return false;
  if (when.immediate !== undefined && when.immediate !== facts.immediate) return false;
  if (when.indirect !== undefined && when.indirect !== facts.indirect) return false;
  return true;
}

/** Ids of the wires and components to light up for this step. */
export function lit(datapath: Datapath, facts: StepFacts | null): Set<string> {
  const ids = new Set<string>();
  if (!facts) return ids;
  for (const binding of datapath.bindings) {
    if (matches(binding.when, facts)) for (const id of binding.highlight) ids.add(id);
  }
  return ids;
}

/** The number a wire label stands for, if known. */
export function wireValue(label: string | undefined, facts: StepFacts | null): number | null {
  if (!facts || !label) return null;
  switch (label) {
    case "pc":
      return facts.pc;
    case "next":
      return facts.nextPc;
    case "ta":
      return facts.ta;
    case "read":
      return facts.read;
    case "write":
      return facts.write;
    case "result":
      return facts.regWrites.A ?? null;
    case "rd":
      return Object.values(facts.regWrites)[0] ?? null;
    default:
      return null;
  }
}
