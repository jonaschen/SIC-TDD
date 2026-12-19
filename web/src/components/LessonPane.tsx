import { useState } from "react";
import type { MessageKey } from "../i18n";
import { findLesson, useCourse } from "../lessons/store";
import { type CheckResult, pick, type Step } from "../lessons/types";
import { useStore } from "../store";
import { CompareView } from "./CompareView";
import { useT } from "./useT";

function Html({ html, className = "prose" }: { html: string; className?: string }) {
  // Lesson HTML is generated at build time from the repository's own content.
  return <div className={className} dangerouslySetInnerHTML={{ __html: html }} />;
}

export function LessonPane({ pcLine }: { pcLine: number | null }) {
  const t = useT();
  const lang = useStore((s) => s.lang);
  const course = useCourse();
  const lesson = findLesson(course.bundle, course.lessonId);
  if (!lesson) return null;
  const step = lesson.steps[course.stepIndex];
  const done = course.progress[lesson.id]?.done ?? [];
  const last = course.stepIndex === lesson.steps.length - 1;

  return (
    <aside className="lesson-pane" data-testid="lesson-pane">
      <header className="lesson-head">
        <button className="link" onClick={course.closeLesson}>{t("lesson.back")}</button>
        <h2>{pick(lesson.title, lang)}</h2>
        <nav className="step-dots" aria-label={t("lesson.step", { n: course.stepIndex + 1, total: lesson.steps.length })}>
          {lesson.steps.map((s, i) => (
            <button key={i} title={`${i + 1}. ${s.type}`} onClick={() => course.goStep(i)}
              className={`dot ${i === course.stepIndex ? "current" : ""} ${done.includes(i) ? "done" : ""}`}>
              {i + 1}
            </button>
          ))}
        </nav>
      </header>

      <div className="lesson-body" data-testid={`step-${step.type}`}>
        <Html html={pick(step.text, lang)} />
        {course.preparing && <p className="muted"><span className="spinner" /> {t("lesson.preparing")}</p>}
        <StepBody step={step} pcLine={pcLine} />
      </div>

      <footer className="lesson-foot">
        <button onClick={() => course.goStep(course.stepIndex - 1)} disabled={course.stepIndex === 0}>
          {t("lesson.prev")}
        </button>
        <span className="muted">{t("lesson.step", { n: course.stepIndex + 1, total: lesson.steps.length })}</span>
        <button className="primary" onClick={course.next} data-testid="next">
          {last ? t("lesson.finish") : t("lesson.next")} →
        </button>
      </footer>
    </aside>
  );
}

function StepBody({ step, pcLine }: { step: Step; pcLine: number | null }) {
  switch (step.type) {
    case "read":
      return null;
    case "watch":
      return <Watch step={step} pcLine={pcLine} />;
    case "predict":
      return <Predict step={step} />;
    case "quiz":
      return <Quiz step={step} />;
    case "exercise":
      return <Exercise step={step} />;
    case "compare":
      return <CompareView programs={step.programs} />;
  }
}

function Watch({ step, pcLine }: { step: Extract<Step, { type: "watch" }>; pcLine: number | null }) {
  const t = useT();
  const lang = useStore((s) => s.lang);
  const note = step.notes.find((n) => n.line === pcLine);
  return (
    <div className="step-extra">
      <p className="callout">{t("lesson.watchHint")}</p>
      {note && (
        <div className="note" data-testid="note">
          <span className="note-line">{t("lesson.noteAt", { line: note.line })}</span>
          <Html html={pick(note.text, lang)} />
        </div>
      )}
    </div>
  );
}

function Predict({ step }: { step: Extract<Step, { type: "predict" }> }) {
  const t = useT();
  const lang = useStore((s) => s.lang);
  const { step: state, submitPrediction, preparing } = useCourse();
  const [input, setInput] = useState("");
  const verdict = state.verdict;
  const a = step.answer;
  const hint = a.cc ? t("predict.ccHint")
    : a.object_code_line !== undefined ? t("predict.textHint")
    : a.format === "hex" || (a.format === undefined && (a.symbol_address !== undefined || a.program_length)) ? t("predict.hexHint")
    : t("predict.decHint");

  return (
    <div className="step-extra">
      <form className="predict" onSubmit={(e) => { e.preventDefault(); submitPrediction(input); }}>
        <input className="mono" value={input} onChange={(e) => setInput(e.target.value)} placeholder={t("predict.placeholder")}
          disabled={!!verdict || preparing} aria-label={t("predict.placeholder")} data-testid="predict-input" />
        <button className="primary" type="submit" disabled={!!verdict || preparing || !input.trim()} data-testid="predict-submit">
          {t("predict.submit")}
        </button>
      </form>
      <small className="muted">{hint}</small>
      {state.invalid && <p className="feedback bad">{t("predict.invalid")}</p>}
      {verdict && (
        <div className={`feedback ${verdict.correct ? "good" : "bad"}`} data-testid="predict-verdict">
          <b>{verdict.correct ? t("predict.correct") : t("predict.wrong", { expected: verdict.expected })}</b>
          {step.explain && <Html html={pick(step.explain, lang)} />}
        </div>
      )}
    </div>
  );
}

function Quiz({ step }: { step: Extract<Step, { type: "quiz" }> }) {
  const t = useT();
  const lang = useStore((s) => s.lang);
  const { step: state, choose } = useCourse();
  const revealed = state.solved;
  const gotIt = revealed && state.wrongChoices.length < 2;
  return (
    <div className="step-extra">
      <ul className="choices">
        {step.choices.map((choice, i) => {
          const status = revealed && i === step.answer ? "right" : state.wrongChoices.includes(i) ? "wrong" : "";
          return (
            <li key={i}>
              <button className={`choice ${status}`} onClick={() => choose(i)} disabled={revealed} data-testid={`choice-${i}`}>
                <span className="choice-key">{String.fromCharCode(65 + i)}</span> {pick(choice, lang)}
              </button>
            </li>
          );
        })}
      </ul>
      {!revealed && state.wrongChoices.length > 0 && <p className="feedback bad">{t("quiz.wrong")}</p>}
      {revealed && (
        <div className={`feedback ${gotIt ? "good" : "bad"}`} data-testid="quiz-feedback">
          <b>{gotIt ? t("quiz.correct") : t("quiz.reveal")}</b>
          {step.explain && <Html html={pick(step.explain, lang)} />}
        </div>
      )}
    </div>
  );
}

function resultMessage(t: ReturnType<typeof useT>, result: CheckResult): string {
  const variant = result.ok ? "ok" : result.code === "halts" && "illegal" in result.params ? "illegal" : "fail";
  return t(`check.${result.code}.${variant}` as MessageKey, result.params);
}

function Exercise({ step }: { step: Extract<Step, { type: "exercise" }> }) {
  const t = useT();
  const lang = useStore((s) => s.lang);
  const loadProgram = useStore((s) => s.loadProgram);
  const { step: state, check, showHint } = useCourse();
  const report = state.report;

  const groups = new Map<string, CheckResult[]>();
  for (const result of report?.results ?? []) {
    const key = result.run === undefined || result.run === null ? t("exercise.static") : t("exercise.run", { n: result.run + 1 });
    groups.set(key, [...(groups.get(key) ?? []), result]);
  }

  return (
    <div className="step-extra">
      <div className="exercise-actions">
        <button className="primary" onClick={check} disabled={state.checking} data-testid="check">
          {state.checking ? t("exercise.checking") : t("exercise.check")}
        </button>
        {step.hints.length > 0 && (
          <button onClick={showHint} disabled={state.hintsShown >= step.hints.length}>
            {t("exercise.hint", { n: state.hintsShown, total: step.hints.length })}
          </button>
        )}
        <button className="link" onClick={() => loadProgram(step.starter)}>{t("exercise.reset")}</button>
      </div>
      {step.hints.slice(0, state.hintsShown).map((hint, i) => (
        <div key={i} className="hint-box"><Html html={pick(hint, lang)} /></div>
      ))}
      {report && (
        <div className={`feedback ${report.passed ? "good" : "bad"}`} data-testid="check-report">
          <b>{report.passed ? `🎉 ${t("exercise.passed")}` : t("exercise.failed")}</b>
          {[...groups].map(([name, results]) => (
            <div key={name} className="check-group">
              <span className="muted">{name}</span>
              <ul className="checks">
                {results.map((result, i) => (
                  <li key={i} className={result.ok ? "ok" : "fail"}>{result.ok ? "✓" : "✗"} {resultMessage(t, result)}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
