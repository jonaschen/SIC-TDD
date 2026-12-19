import { create } from "zustand";
import type { Lang, MessageKey } from "./i18n";
import type { CheckReport, CheckSpec } from "./lessons/types";
import { SimClient } from "./sim/client";
import type { Radix } from "./sim/format";
import { lineToAddress } from "./sim/lines";
import { applyMemory, changedRegisters, writtenAddresses } from "./sim/memory";
import type { AssemblyResult, Hello, LoadResult, View, Measurement, MicroarchOptions } from "./sim/types";

const STORAGE_KEY = "cpusim.source";
const ISA_KEY = "cpusim.isa";
/** Each ISA keeps its own sandbox program. */
const sourceKey = (isa: string) => (isa === "sic" ? STORAGE_KEY : `${STORAGE_KEY}.${isa}`);
const sandboxIsa = () => localStorage.getItem(ISA_KEY) ?? "sic";
const MICROARCH_KEY = "cpusim.microarch";
interface MicroarchChoice {
  id: string;
  options: MicroarchOptions;
}
const sandboxMicroarch = (): MicroarchChoice => {
  try {
    return { id: "functional", options: {}, ...JSON.parse(localStorage.getItem(MICROARCH_KEY) ?? "{}") };
  } catch {
    return { id: "functional", options: {} };
  }
};
const sameChoice = (a: MicroarchChoice, b: MicroarchChoice) =>
  a.id === b.id && JSON.stringify(a.options) === JSON.stringify(b.options);
const CHUNK = 20_000; // instructions per call when running at full speed

export interface Status {
  key: MessageKey;
  detail?: string; // free text, e.g. an exception message
  tone: "info" | "ok" | "warn" | "error";
}

interface State {
  phase: "loading" | "ready" | "error";
  hello: Hello | null;
  isa: string; // ISA of the machine in the worker
  microarch: MicroarchChoice; // microarchitecture (and its options) in the worker
  status: Status;
  lang: Lang;
  radix: Radix;

  source: string;
  dirty: boolean; // source changed since the last successful assembly
  assembly: AssemblyResult | null;
  examples: string[];
  /** What the loader did; `load.offset` is the relocation (0 = loaded as assembled). */
  load: LoadResult | null;
  /** Chosen load address (null = the address in the H record). */
  loadAddress: number | null;

  view: View | null;
  memory: Uint8Array;
  written: Set<number>;
  changedRegs: Set<string>;

  breakpointLines: Set<number>;
  inputText: string;
  /** Bytes a visualization wants to point at in the memory view. */
  memoryFocus: { start: number; length: number; tone: "load" | "modify" } | null;

  running: boolean;
  speed: number; // steps per second while running; 0 = as fast as possible
  fast: boolean; // full-speed runs skip event recording (no undo)

  init(): Promise<void>;
  /** Replace the editor contents; `persist` saves it as the sandbox program. */
  setSource(source: string, persist?: boolean): void;
  /** Load a program into the editor (not the sandbox copy) and assemble it. */
  loadProgram(source: string): Promise<void>;
  /** Back to the sandbox program saved in localStorage. */
  loadSandbox(): Promise<void>;
  /** Switch the machine to another ISA; `sandbox` also makes it the sandbox's ISA and loads its program. */
  setIsa(isa: string, sandbox?: boolean): Promise<void>;
  /** Switch the microarchitecture; the loaded program is kept. `sandbox` remembers the choice. */
  setMicroarch(id: string, options?: MicroarchOptions, sandbox?: boolean): Promise<void>;
  /** Run the program to its end without animation (for predictions about the whole run). */
  finish(): Promise<void>;
  /** Run until the PC reaches the instruction on `line` (no-op if already there). */
  runToLine(line: number): Promise<void>;
  check(source: string, spec: CheckSpec): Promise<CheckReport | null>;
  compare(programs: { isa: string; source: string; input?: string }[]): Promise<Measurement[] | null>;
  loadExample(name: string): Promise<void>;
  assemble(): Promise<void>;
  /** Reload the program at another address (null = as assembled). */
  relocate(address: number | null): Promise<void>;
  reset(): Promise<void>;
  step(): Promise<void>;
  undo(): Promise<void>;
  run(): Promise<void>;
  stop(): void;
  toggleBreakpoint(line: number): Promise<void>;
  setInput(text: string): Promise<void>;
  setMemoryFocus(focus: State["memoryFocus"]): void;
  setLang(lang: Lang): void;
  setRadix(radix: Radix): void;
  setSpeed(speed: number): void;
  setFast(fast: boolean): void;
}

let client: SimClient | null = null;
let stopRequested = false;

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function initialLang(): Lang {
  const saved = localStorage.getItem("cpusim.lang");
  if (saved === "en" || saved === "zh-TW") return saved;
  return navigator.language.toLowerCase().startsWith("zh") ? "zh-TW" : "en";
}

export const useStore = create<State>((set, get) => {
  /** Merge a view from the core into the state. */
  function applyView(view: View, extra: Partial<State> = {}) {
    set((s) => ({
      view,
      memory: applyMemory(s.memory, view),
      written: writtenAddresses(view),
      changedRegs: changedRegisters(view),
      ...extra,
    }));
  }

  function fail(error: unknown) {
    set({ status: { key: "status.ready", detail: String((error as Error).message ?? error), tone: "error" }, running: false });
  }

  function statusFor(view: View): Status | null {
    if (view.reason === "error") return { key: "status.illegal", detail: view.error, tone: "error" };
    if (view.reason === "breakpoint") return { key: "status.breakpoint", tone: "warn" };
    if (view.halted) return { key: "status.halted", tone: "ok" };
    if (view.reason === "max_steps") return { key: "status.max_steps", tone: "warn" };
    return null;
  }

  let initPromise: Promise<void> | null = null;

  async function initialise() {
    client = new SimClient();
    try {
      let hello = await client.ready;
      if (get().isa !== "sic") {
        const switched = await client.setIsa(get().isa);
        hello = switched.hello;
      }
      if (get().microarch.id !== "functional") {
        const switched = await client.setMicroarch(get().microarch.id, get().microarch.options);
        hello = switched.hello;
      }
      const examples = await client.examples();
      set({ hello, examples, phase: "ready", status: { key: "status.noProgram", tone: "info" } });
      if (get().source) await get().assemble();
      else await get().loadExample("copy");
    } catch (error) {
      set({ phase: "error", status: { key: "status.error", detail: String(error), tone: "error" } });
    }
  }

  async function syncBreakpoints() {
    const { assembly, breakpointLines } = get();
    if (!client || !assembly?.ok) return;
    const map = lineToAddress(assembly.listing, get().load?.offset ?? 0);
    const addresses = [...breakpointLines].map((line) => map.get(line)).filter((a): a is number => a !== undefined);
    await client.setBreakpoints(addresses);
  }

  return {
    phase: "loading",
    hello: null,
    isa: sandboxIsa(),
    microarch: sandboxMicroarch(),
    status: { key: "status.loading", tone: "info" },
    lang: initialLang(),
    radix: "hex",
    source: localStorage.getItem(sourceKey(sandboxIsa())) ?? "",
    dirty: true,
    assembly: null,
    examples: [],
    load: null,
    loadAddress: null,
    memoryFocus: null,
    view: null,
    memory: new Uint8Array(0),
    written: new Set(),
    changedRegs: new Set(),
    breakpointLines: new Set(),
    inputText: "",
    running: false,
    speed: 0,
    fast: false,

    init() {
      initPromise ??= initialise();
      return initPromise;
    },

    setSource(source, persist = true) {
      if (persist) localStorage.setItem(sourceKey(get().isa), source);
      set({ source, dirty: true, status: { key: "status.dirty", tone: "warn" } });
    },

    async loadProgram(source) {
      get().stop();
      set({ source, dirty: true, breakpointLines: new Set(), loadAddress: null });
      await get().assemble();
    },

    async loadSandbox() {
      await get().init();
      if (get().isa !== sandboxIsa()) await get().setIsa(sandboxIsa());
      const choice = sandboxMicroarch();
      if (!sameChoice(get().microarch, choice)) await get().setMicroarch(choice.id, choice.options);
      const saved = localStorage.getItem(sourceKey(get().isa));
      if (saved) await get().loadProgram(saved);
      else await get().loadExample("copy");
    },

    async setMicroarch(id, options = {}, sandbox = false) {
      const choice = { id, options };
      if (sandbox) localStorage.setItem(MICROARCH_KEY, JSON.stringify(choice));
      const previous = get().microarch;
      if (sameChoice(choice, previous) && client) return;
      set({ microarch: choice }); // show the choice at once (controlled inputs); the worker follows
      await get().init();
      if (!client) return;
      get().stop();
      try {
        const result = await client.setMicroarch(id, options);
        set({ hello: result.hello, load: result.load ?? get().load });
        applyView(result.view);
      } catch (error) {
        set({ microarch: previous });
        fail(error);
      }
    },

    async finish() {
      if (!client || !get().assembly?.ok) return;
      try {
        for (let chunk = 0; chunk < 50; chunk++) {
          const view = await client.run(CHUNK, false);
          applyView(view);
          if (view.halted || view.reason === "error" || view.reason === "breakpoint") break;
        }
      } catch (error) {
        fail(error);
      }
    },

    async setIsa(isa, sandbox = false) {
      await get().init();
      if (!client) return;
      get().stop();
      if (sandbox) localStorage.setItem(ISA_KEY, isa);
      if (isa !== get().isa) {
        try {
          const { hello, view } = await client.setIsa(isa);
          const examples = await client.examples();
          set({ isa, hello, examples, assembly: null, load: null, loadAddress: null, breakpointLines: new Set() });
          applyView(view);
        } catch (error) {
          fail(error);
          return;
        }
      }
      if (sandbox) {
        const saved = localStorage.getItem(sourceKey(isa));
        if (saved) await get().loadProgram(saved);
        else await get().loadExample("copy");
      }
    },

    async runToLine(line) {
      const { assembly, view } = get();
      if (!client || !assembly?.ok) return;
      const address = lineToAddress(assembly.listing, get().load?.offset ?? 0).get(line);
      if (address === undefined || view?.pc === address) return;
      try {
        await client.setBreakpoints([address]);
        applyView(await client.run(10_000, false), { status: { key: "status.ready", tone: "ok" } });
      } catch (error) {
        fail(error);
      } finally {
        await syncBreakpoints();
      }
    },

    async compare(programs) {
      await get().init();
      if (!client) return null;
      try {
        return await client.compare(programs);
      } catch (error) {
        fail(error);
        return null;
      }
    },

    async check(source, spec) {
      if (!client) return null;
      try {
        return await client.check(source, spec);
      } catch (error) {
        fail(error);
        return null;
      }
    },

    async loadExample(name) {
      if (!client) return;
      const source = await client.example(name);
      get().setSource(source);
      set({ breakpointLines: new Set() });
      await get().assemble();
    },

    async assemble() {
      if (!client || get().running) return;
      try {
        const { assembly, load, view } = await client.assemble(get().source, get().loadAddress);
        if (assembly.ok) {
          applyView(view, { assembly, load, dirty: false, status: { key: "status.ready", tone: "ok" } });
          await syncBreakpoints();
          if (get().inputText) applyView(await client.setInput(get().inputText));
        } else {
          set({ assembly, status: { key: "asm.errors", detail: `${assembly.errors.length}`, tone: "error" } });
        }
      } catch (error) {
        fail(error);
      }
    },

    async relocate(address) {
      if (!client || !get().assembly?.ok || get().dirty) return;
      get().stop();
      try {
        const { load, view } = await client.load(address);
        applyView(view, { load, loadAddress: address, status: { key: "status.ready", tone: "ok" } });
        await syncBreakpoints();
      } catch (error) {
        fail(error);
      }
    },

    async reset() {
      if (!client) return;
      get().stop();
      try {
        applyView(await client.reset(), { status: { key: "status.ready", tone: "ok" } });
      } catch (error) {
        fail(error);
      }
    },

    async step() {
      if (!client || get().running) return;
      try {
        const view = await client.step(1);
        applyView(view, { status: statusFor(view) ?? { key: "status.ready", tone: "ok" } });
      } catch (error) {
        fail(error);
      }
    },

    async undo() {
      if (!client || get().running) return;
      try {
        applyView(await client.undo(1), { status: { key: "status.ready", tone: "ok" } });
      } catch (error) {
        fail(error);
      }
    },

    async run() {
      if (!client || get().running || !get().assembly?.ok) return;
      stopRequested = false;
      set({ running: true, status: { key: "status.running", tone: "info" } });
      try {
        for (;;) {
          const { speed, fast } = get();
          let view: View;
          if (speed === 0) {
            view = await client.run(CHUNK, fast);
          } else {
            view = await client.step(1);
            if (view.breakpoints.includes(view.pc)) view = { ...view, reason: "breakpoint" };
          }
          applyView(view);
          const done = statusFor(view);
          if (done && done.key !== "status.max_steps") {
            set({ status: done });
            break;
          }
          if (stopRequested) {
            set({ status: { key: "status.ready", tone: "info" } });
            break;
          }
          await sleep(speed === 0 ? 0 : 1000 / speed);
        }
      } catch (error) {
        fail(error);
      } finally {
        set({ running: false });
      }
    },

    stop() {
      stopRequested = true;
    },

    async toggleBreakpoint(line) {
      const next = new Set(get().breakpointLines);
      if (next.has(line)) next.delete(line);
      else next.add(line);
      set({ breakpointLines: next });
      await syncBreakpoints();
    },

    async setInput(text) {
      set({ inputText: text });
      if (!client || get().phase !== "ready") return;
      try {
        applyView(await client.setInput(text));
      } catch (error) {
        fail(error);
      }
    },

    setMemoryFocus(memoryFocus) {
      set({ memoryFocus });
    },

    setLang(lang) {
      localStorage.setItem("cpusim.lang", lang);
      document.documentElement.lang = lang;
      set({ lang });
    },
    setRadix: (radix) => set({ radix }),
    setSpeed: (speed) => set({ speed }),
    setFast: (fast) => set({ fast }),
  };
});

/** Hook returning a translate function bound to the current language. */
export { translate } from "./i18n";

/** Hex digits for an address: 4 for SIC's 32 KB memory, 5 for SIC/XE's 1 MB. */
export const useAddrWidth = () => useStore((s) => ((s.hello?.describe.isa.memory.size ?? 0) > 0x10000 ? 5 : 4));
