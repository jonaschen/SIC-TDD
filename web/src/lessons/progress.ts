// Learning progress, kept in localStorage (no account or server needed).
import type { Bundle } from "./types";

export interface LessonProgress {
  done: number[]; // indices of completed steps
  code: Record<number, string>; // saved exercise code by step index
}

export type Progress = Record<string, LessonProgress>;

const KEY = "cpusim.progress.v1";

export function loadProgress(storage: Pick<Storage, "getItem"> = localStorage): Progress {
  try {
    const parsed = JSON.parse(storage.getItem(KEY) ?? "{}");
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

export function saveProgress(progress: Progress, storage: Pick<Storage, "setItem"> = localStorage): void {
  storage.setItem(KEY, JSON.stringify(progress));
}

export function markDone(progress: Progress, lessonId: string, step: number): Progress {
  const lesson = progress[lessonId] ?? { done: [], code: {} };
  if (lesson.done.includes(step)) return progress;
  return { ...progress, [lessonId]: { ...lesson, done: [...lesson.done, step].sort((a, b) => a - b) } };
}

export function saveCode(progress: Progress, lessonId: string, step: number, code: string): Progress {
  const lesson = progress[lessonId] ?? { done: [], code: {} };
  return { ...progress, [lessonId]: { ...lesson, code: { ...lesson.code, [step]: code } } };
}

export function lessonStats(progress: Progress, lessonId: string, steps: number) {
  const done = progress[lessonId]?.done.filter((i) => i < steps).length ?? 0;
  return { done, total: steps, complete: done >= steps };
}

/** The first lesson that is not complete (to continue where the learner left off). */
export function nextLesson(bundle: Bundle, progress: Progress): string | null {
  for (const unit of bundle.units) {
    for (const lesson of unit.lessons) {
      if (!lessonStats(progress, lesson.id, lesson.steps.length).complete) return lesson.id;
    }
  }
  return null;
}
