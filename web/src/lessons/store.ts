// Course state: which lesson / step is open, per-step interaction state and progress.
import { create } from "zustand";
import { conditionCode } from "../sim/format";
import { useStore as useSim } from "../store";
import { judge, type Verdict } from "./answers";
import { loadProgress, markDone, type Progress, saveCode, saveProgress } from "./progress";
import { type Bundle, type CheckReport, isAssemblyAnswer, isRunAnswer, type Lesson, type Step } from "./types";

export type Mode = "course" | "sandbox";

interface StepState {
  // predict
  verdict: Verdict | null;
  invalid: boolean;
  // quiz
  wrongChoices: number[];
  solved: boolean;
  // exercise
  report: CheckReport | null;
  checking: boolean;
  hintsShown: number;
}

const freshStep = (): StepState => ({
  verdict: null,
  invalid: false,
  wrongChoices: [],
  solved: false,
  report: null,
  checking: false,
  hintsShown: 0,
});

interface CourseState {
  bundle: Bundle | null;
  mode: Mode;
  lessonId: string | null;
  stepIndex: number;
  progress: Progress;
  step: StepState;
  preparing: boolean; // loading the step's program into the simulator

  loadBundle(): Promise<void>;
  setMode(mode: Mode): Promise<void>;
  openLesson(id: string): Promise<void>;
  closeLesson(): void;
  goStep(index: number): Promise<void>;
  next(): Promise<void>;
  submitPrediction(input: string): Promise<void>;
  choose(choice: number): void;
  check(): Promise<void>;
  showHint(): void;
  saveExerciseCode(code: string): void;
}

export function findLesson(bundle: Bundle | null, id: string | null): Lesson | null {
  if (!bundle || !id) return null;
  for (const unit of bundle.units) for (const lesson of unit.lessons) if (lesson.id === id) return lesson;
  return null;
}

/** The program a step shows in the editor, if it has its own. */
function ownProgram(step: Step | undefined): string | undefined {
  // Exercises use saved code or the starter; comparisons show their programs in the pane.
  if (!step || step.type === "exercise" || step.type === "compare") return undefined;
  return step.program;
}

const hasProgram = (step: Step | undefined) => !!step && (step.type === "exercise" || ownProgram(step) !== undefined);

/** The program of the closest step that has one, looking forward first. */
function nearestProgram(lesson: Lesson, index: number, progress: Progress): string | null {
  const indices = lesson.steps.map((_, i) => i);
  const order = [...indices.filter((i) => i > index), ...indices.filter((i) => i < index).reverse()];
  for (const i of order) {
    const step = lesson.steps[i];
    const own = ownProgram(step);
    if (own !== undefined) return own;
    if (step.type === "exercise") return progress[lesson.id]?.code[i] ?? step.starter;
  }
  return null;
}

export const useCourse = create<CourseState>((set, get) => {
  const lesson = () => findLesson(get().bundle, get().lessonId);
  const currentStep = (): Step | undefined => lesson()?.steps[get().stepIndex];

  function complete() {
    const id = get().lessonId;
    if (!id) return;
    const progress = markDone(get().progress, id, get().stepIndex);
    if (progress !== get().progress) {
      saveProgress(progress);
      set({ progress });
    }
  }

  async function enterStep(index: number) {
    const current = lesson();
    if (!current) return;
    const step = current.steps[Math.max(0, Math.min(index, current.steps.length - 1))];
    set({ stepIndex: current.steps.indexOf(step), step: freshStep(), preparing: hasProgram(step) });
    const sim = useSim.getState();
    try {
      if (hasProgram(step)) await sim.init(); // the simulator may still be starting
      const isa = current.isa ?? "sic";
      if (useSim.getState().isa !== isa) await sim.setIsa(isa);
      const microarch = current.microarch ?? "functional";
      const options = step.microarchOptions ?? current.microarchOptions ?? {};
      if (hasProgram(step) || useSim.getState().microarch.id !== microarch) await sim.setMicroarch(microarch, options);
      if (step.type === "watch" || step.type === "read" || step.type === "quiz") {
        if (step.program !== undefined && step.program !== useSim.getState().source) await sim.loadProgram(step.program);
      }
      if (step.type === "predict") {
        await sim.loadProgram(step.program);
        if (step.stopAtLine !== undefined) await useSim.getState().runToLine(step.stopAtLine);
      }
      if (step.type === "exercise") {
        const saved = get().progress[current.id]?.code[get().stepIndex];
        await sim.loadProgram(saved ?? step.starter);
      }
      if (!hasProgram(step)) {
        // Read and quiz steps show the lesson's nearest program instead of whatever
        // the editor held before; keep it untouched if it is already there.
        const source = nearestProgram(current, get().stepIndex, get().progress);
        if (source !== null && source !== useSim.getState().source) {
          await sim.init();
          await sim.loadProgram(source);
        }
      }
    } finally {
      set({ preparing: false });
    }
  }

  return {
    bundle: null,
    mode: (localStorage.getItem("cpusim.mode") as Mode) ?? "course",
    lessonId: null,
    stepIndex: 0,
    progress: loadProgress(),
    step: freshStep(),
    preparing: false,

    async loadBundle() {
      if (get().bundle) return;
      const response = await fetch(new URL("lessons.json", new URL(import.meta.env.BASE_URL, window.location.href)));
      set({ bundle: (await response.json()) as Bundle });
    },

    async setMode(mode) {
      localStorage.setItem("cpusim.mode", mode);
      set({ mode });
      if (mode === "sandbox") await useSim.getState().loadSandbox();
      else if (get().lessonId) await enterStep(get().stepIndex);
    },

    async openLesson(id) {
      const target = findLesson(get().bundle, id);
      if (!target) return;
      const done = get().progress[id]?.done ?? [];
      const first = target.steps.findIndex((_, i) => !done.includes(i));
      set({ lessonId: id });
      await enterStep(first === -1 ? 0 : first);
    },

    closeLesson() {
      set({ lessonId: null, step: freshStep() });
    },

    async goStep(index) {
      await enterStep(index);
    },

    async next() {
      const step = currentStep();
      if (step && (step.type === "read" || step.type === "watch")) complete();
      const current = lesson();
      if (!current) return;
      if (get().stepIndex + 1 < current.steps.length) await enterStep(get().stepIndex + 1);
      else get().closeLesson();
    },

    async submitPrediction(input) {
      const step = currentStep();
      if (step?.type !== "predict" || get().step.verdict) return;
      const probe = judge(step.answer, input, { registers: {}, readWord: () => 0, cc: "" });
      if (!probe.valid) {
        set({ step: { ...get().step, invalid: true } });
        return;
      }
      const fromAssembly = isAssemblyAnswer(step.answer);
      if (isRunAnswer(step.answer)) await useSim.getState().finish(); // the question is about the whole run
      else if (!fromAssembly) await useSim.getState().step(); // execute the instruction the question is about
      const { view, memory, assembly, load, hello } = useSim.getState();
      const isaInfo = hello?.describe.isa as { memory: { word_size?: number; byteorder?: string } } | undefined;
      const wordSize = isaInfo?.memory.word_size ?? 3;
      const little = isaInfo?.memory.byteorder === "little";
      const actual = {
        width: wordSize * 8,
        stats: view?.stats as Record<string, number | null> | undefined,
        registers: view?.registers ?? {},
        cc: conditionCode(view?.registers.SW ?? 0),
        readWord: (symbol: string) => {
          const symbolAddress = assembly?.symbols[symbol] ?? assembly?.symbols[symbol.toUpperCase()];
          if (symbolAddress === undefined) return null;
          const address = symbolAddress + (load?.offset ?? 0);
          let value = 0;
          for (let i = 0; i < wordSize; i++) {
            const byte = memory[address + (little ? wordSize - 1 - i : i)];
            value = value * 256 + byte;
          }
          return value;
        },
        symbols: assembly?.symbols,
        objectCode: Object.fromEntries((assembly?.listing ?? []).map((l) => [l.lineno, l.object_code])),
        programLength: assembly?.length,
      };
      set({ step: { ...get().step, invalid: false, verdict: judge(step.answer, input, actual) } });
      complete();
    },

    choose(choice) {
      const step = currentStep();
      if (step?.type !== "quiz" || get().step.solved) return;
      if (choice === step.answer) {
        set({ step: { ...get().step, solved: true } });
        complete();
      } else if (!get().step.wrongChoices.includes(choice)) {
        const wrongChoices = [...get().step.wrongChoices, choice];
        // After two wrong answers, reveal the right one so nobody gets stuck.
        set({ step: { ...get().step, wrongChoices, solved: wrongChoices.length >= 2 } });
        if (wrongChoices.length >= 2) complete();
      }
    },

    async check() {
      const step = currentStep();
      if (step?.type !== "exercise" || get().step.checking) return;
      const source = useSim.getState().source;
      get().saveExerciseCode(source);
      set({ step: { ...get().step, checking: true } });
      const report = await useSim.getState().check(source, step.spec);
      set({ step: { ...get().step, checking: false, report } });
      if (report?.passed) complete();
    },

    showHint() {
      const step = currentStep();
      if (step?.type !== "exercise") return;
      set({ step: { ...get().step, hintsShown: Math.min(get().step.hintsShown + 1, step.hints.length) } });
    },

    saveExerciseCode(code) {
      const id = get().lessonId;
      if (!id || currentStep()?.type !== "exercise") return;
      const progress = saveCode(get().progress, id, get().stepIndex, code);
      saveProgress(progress);
      set({ progress });
    },
  };
});
