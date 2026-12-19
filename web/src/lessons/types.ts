// Shape of public/lessons.json, produced by scripts/lessons.mjs.
import type { Lang } from "../i18n";

export type Localized = Partial<Record<Lang, string>>;

export interface PredictAnswer {
  register?: string;
  symbol?: string;
  cc?: boolean;
  format?: "dec" | "hex";
}

export interface CheckSpec {
  static: Record<string, unknown>[];
  runs: { setup?: unknown[]; input?: string; max_steps?: number; checks: Record<string, unknown>[] }[];
}

export type Step =
  | { type: "read"; text: Localized }
  | { type: "watch"; text: Localized; program: string; notes: { line: number; text: Localized }[] }
  | { type: "predict"; text: Localized; program: string; stopAtLine: number; answer: PredictAnswer; explain?: Localized }
  | { type: "quiz"; text: Localized; choices: Localized[]; answer: number; explain?: Localized }
  | { type: "exercise"; text: Localized; starter: string; spec: CheckSpec; hints: Localized[] };

export type PanelId = "registers" | "memory" | "console" | "assembler";

export interface Lesson {
  id: string;
  title: Localized;
  summary: Localized;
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
