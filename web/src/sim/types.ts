// Types of the JSON API exposed by core/src/cpusim/api.py (API_VERSION 1).

export interface SimEvent {
  kind: "reg_write" | "mem_read" | "mem_write" | "device_io" | "trap" | "retire";
  [key: string]: unknown;
}

export interface MemoryBlock {
  addr: number;
  data: string; // base64
}

export interface View {
  isa: string;
  microarch: string;
  pc: number;
  registers: Record<string, number>;
  halted: boolean;
  can_undo: boolean;
  stats: { cycles: number; retired: number; cpi: number | null };
  events: SimEvent[];
  output: string;
  input_remaining: number;
  breakpoints: number[];
  memory_full?: string;
  memory_blocks: MemoryBlock[];
  executed?: number;
  undone?: number;
  reason?: "halted" | "breakpoint" | "max_steps" | "error";
  error?: string; // with reason "error": the program reached an illegal instruction
}

export interface ListingLine {
  lineno: number;
  address: number | null;
  label: string | null;
  mnemonic: string | null;
  operand: string | null;
  object_code: string;
  source: string;
  symbol_added: boolean;
  size: number;
}

/** Pass-by-pass record of the assembler (for the assembler animation). */
export interface AssemblyProcess {
  pass1: { line: number; locctr: number | null; size: number; symbol: string | null }[];
  pass2: {
    line: number;
    code: string;
    pieces: [number, number][]; // [T record index, bytes]
    modification: string | null;
    flush: boolean;
    error: string | null;
  }[];
  records: string[]; // the final object program
}

export interface LoadStep {
  record: number;
  text: string;
  kind: "H" | "T" | "M" | "E";
  address: number | null;
  length: number;
  before: string;
  after: string;
  name: string;
  pc: number | null;
}

export interface LoadResult {
  name: string;
  start: number;
  load_address: number;
  offset: number;
  length: number;
  entry: number | null;
  steps: LoadStep[];
}

export interface AssemblyResult {
  ok: boolean;
  object_code: string;
  listing: ListingLine[];
  symbols: Record<string, number>;
  errors: { line: number; message: string }[];
  program_name: string;
  start: number;
  length: number;
  entry: number;
  relocatable: boolean;
  process?: AssemblyProcess;
}

export interface RegisterInfo {
  name: string;
  width: number;
  description: string;
}

export interface Hello {
  api_version: number;
  core_version: string;
  isas: string[];
  microarchs: string[];
  describe: {
    isa: { id: string; name: string; registers: RegisterInfo[]; memory: { size: number } };
    microarch: { id: string; name: string };
  };
  devices: { input: number; output: number };
}
