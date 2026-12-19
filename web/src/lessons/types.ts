// Shape of public/lessons.json, produced by scripts/lessons.mjs.
import type { Lang } from "../i18n";
import type { MicroarchOptions } from "../sim/types";
import type { Datapath } from "../viz/datapath";

export type Localized = Partial<Record<Lang, string>>;

export interface PredictAnswer {
  // Answered after running to `stopAtLine` and executing one instruction:
  register?: string;
  symbol?: string; // the memory word at a label
  cc?: boolean;
  // Answered from the assembler's output, without running:
  symbol_address?: string;
  object_code_line?: number;
  program_length?: boolean;
  // Answered after running the whole program (pipeline lessons):
  stat?: "cycles" | "retired" | "stall_cycles" | "forwards" | "mispredicts" | "flushed"
    | "cache_hits" | "cache_misses" | "cache_compulsory" | "cache_capacity" | "cache_conflict" | "cache_writebacks";
  format?: "dec" | "hex";
}

/** True if the answer comes from the assembly rather than from executing. */
export const isRunAnswer = (a: PredictAnswer) => a.stat !== undefined;

export const isAssemblyAnswer = (a: PredictAnswer) =>
  a.symbol_address !== undefined || a.object_code_line !== undefined || !!a.program_length;

export interface CheckSpec {
  static: Record<string, unknown>[];
  runs: { setup?: unknown[]; input?: string; max_steps?: number; checks: Record<string, unknown>[] }[];
}

type StepBody =
  | { type: "read"; text: Localized; program?: string }
  | { type: "watch"; text: Localized; program: string; notes: { line: number; text: Localized }[] }
  | { type: "predict"; text: Localized; program: string; stopAtLine?: number; answer: PredictAnswer; explain?: Localized }
  | { type: "quiz"; text: Localized; choices: Localized[]; answer: number; explain?: Localized; program?: string }
  | { type: "exercise"; text: Localized; starter: string; spec: CheckSpec; hints: Localized[] }
  | { type: "compare"; text: Localized; programs: CompareProgram[] };

/** Every step may switch the microarchitecture options (e.g. forwarding off for one step). */
export type Step = StepBody & { microarchOptions?: MicroarchOptions };

/** One side of a side-by-side comparison. */
export interface CompareProgram {
  isa: string;
  label?: Localized;
  source: string;
  input?: string;
}

export type PanelId = "registers" | "memory" | "console" | "assembler" | "datapath" | "process" | "loader" | "ea" | "pipeline" | "cache";

export interface Lesson {
  id: string;
  title: Localized;
  summary: Localized;
  isa?: string; // "sic" (default), "sicxe" or "rv32i"
  microarch?: string; // "functional" (default) or "pipe5"
  microarchOptions?: MicroarchOptions;
  panels: PanelId[] | null;
  steps: Step[];
}

export interface Unit {
  id: string;
  title: Localized;
  summary: Localized;
  lessons: Lesson[];
}

export interface Bundle {
  units: Unit[];
  datapaths: Record<string, Datapath>;
}

export interface CheckResult {
  code: string;
  ok: boolean;
  params: Record<string, string | number>;
  run?: number;
}

export interface CheckReport {
  passed: boolean;
  results: CheckResult[];
  errors: { line: number; message: string }[];
}

/** Pick the text for `lang`, falling back to Traditional Chinese. */
export function pick(text: Localized | undefined, lang: Lang): string {
  return text?.[lang] ?? text?.["zh-TW"] ?? "";
}
