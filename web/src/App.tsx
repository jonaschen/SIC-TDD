import { type ReactNode, useEffect, useMemo } from "react";
import { AssemblerPanel } from "./components/AssemblerPanel";
import { AssemblyProcessView } from "./components/AssemblyProcessView";
import { ConsolePanel } from "./components/ConsolePanel";
import { CourseHome } from "./components/CourseHome";
import { DatapathView } from "./components/DatapathView";
import { EAView } from "./components/EAView";
import { CacheView } from "./components/CacheView";
import { PipelineView } from "./components/PipelineView";
import { Editor } from "./components/Editor";
import { LessonPane } from "./components/LessonPane";
import { LoaderView } from "./components/LoaderView";
import { MemoryView } from "./components/MemoryView";
import { PanelSwitch } from "./components/PanelSwitch";
import { Registers } from "./components/Registers";
import { StatusBar } from "./components/StatusBar";
import { Toolbar } from "./components/Toolbar";
import { useT } from "./components/useT";
import { findLesson, useCourse } from "./lessons/store";
import type { PanelId } from "./lessons/types";
import { addressToLine } from "./sim/lines";
import { useStore } from "./store";

const DEFAULT_PANELS: PanelId[] = ["registers", "console", "memory", "assembler"];
const PANEL_ORDER: PanelId[] = ["cache", "pipeline", "datapath", "ea", "registers", "console", "process", "loader", "memory", "assembler"];

const PANELS: Record<PanelId, () => ReactNode> = {
  registers: () => <Registers key="registers" />,
  console: () => <ConsolePanel key="console" />,
  memory: () => <MemoryView key="memory" />,
  assembler: () => <AssemblerPanel key="assembler" />,
  datapath: () => <DatapathView key="datapath" />,
  process: () => <AssemblyProcessView key="process" />,
  loader: () => <LoaderView key="loader" />,
  ea: () => <EAView key="ea" />,
  pipeline: () => <PipelineView key="pipeline" />,
  cache: () => <CacheView key="cache" />,
};

export function App() {
  const t = useT();
  const s = useStore();
  const course = useCourse();
  const lesson = findLesson(course.bundle, course.lessonId);
  const inLesson = course.mode === "course" && !!lesson;
  const onHome = course.mode === "course" && !lesson;

  useEffect(() => {
    document.documentElement.lang = s.lang;
    s.init();
    course.loadBundle();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const st = useStore.getState();
      if (e.key === "F10" && e.shiftKey) st.undo();
      else if (e.key === "F10") st.step();
      else if (e.key === "F5") (st.running ? st.stop : st.run)();
      else if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) st.assemble();
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const offset = s.load?.offset ?? 0;
  const lineOf = useMemo(
    () => (s.assembly?.ok ? addressToLine(s.assembly.listing, offset) : new Map<number, number>()),
    [s.assembly, offset],
  );
  const pcLine = s.view && !s.dirty ? lineOf.get(s.view.pc) ?? null : null;

  const onEdit = (source: string) => {
    s.setSource(source, !inLesson); // lesson code is saved per exercise, not as the sandbox program
    if (inLesson) course.saveExerciseCode(source);
  };

  const panels = inLesson ? lesson.panels ?? DEFAULT_PANELS : DEFAULT_PANELS;

  return (
    <div className="app">
      <header className="topbar">
        <h1>{t("app.title")} <small>{t("app.subtitle")}</small></h1>
        <nav className="modes seg" aria-label="mode">
          <button className={course.mode === "course" ? "on" : ""} onClick={() => course.setMode("course")} data-testid="mode-course">
            📘 {t("mode.course")}
          </button>
          <button className={course.mode === "sandbox" ? "on" : ""} onClick={() => course.setMode("sandbox")} data-testid="mode-sandbox">
            🧪 {t("mode.sandbox")}
          </button>
        </nav>
        <span className="grow" />
        <button className="link" onClick={() => s.setLang(s.lang === "zh-TW" ? "en" : "zh-TW")}>{t("lang.switch")}</button>
      </header>
      {!onHome && <Toolbar sandbox={!inLesson} />}
      {s.phase !== "ready" && (
        <div className={`banner ${s.phase}`} data-testid="banner">
          {s.phase === "loading" && <span className="spinner" />}
          {t(s.status.key)}{s.status.detail ? `: ${s.status.detail}` : ""}
        </div>
      )}
      {onHome ? (
        <main className="home-scroll"><CourseHome /></main>
      ) : inLesson ? (
        <main className="workspace lesson-layout">
          <LessonPane pcLine={pcLine} />
          <div className="col-editor">
            <Editor source={s.source} onChange={onEdit} breakpoints={s.breakpointLines}
              onToggleBreakpoint={s.toggleBreakpoint} pcLine={pcLine} assembly={s.assembly} isa={s.isa} />
          </div>
          <div className="col-panels">{PANEL_ORDER.filter((p) => panels.includes(p)).map((p) => PANELS[p]())}</div>
        </main>
      ) : (
        <main className="workspace">
          <div className="col-editor">
            <Editor source={s.source} onChange={onEdit} breakpoints={s.breakpointLines}
              onToggleBreakpoint={s.toggleBreakpoint} pcLine={pcLine} assembly={s.assembly} isa={s.isa} />
            <p className="hint">{t("editor.breakpointHint")} · F10 / Shift+F10 / F5 / Ctrl+Enter</p>
          </div>
          <div className="col-state">
            <Registers />
            <ConsolePanel />
          </div>
          <div className="col-memory">
            <PanelSwitch id="top" options={[
              { key: "memory", label: t("panel.memory"), render: PANELS.memory },
              { key: "datapath", label: t("panel.datapath"), render: PANELS.datapath },
              { key: "ea", label: t("panel.ea"), render: PANELS.ea },
              { key: "pipeline", label: t("panel.pipeline"), render: PANELS.pipeline },
              { key: "cache", label: t("panel.cache"), render: () => <CacheView editable /> },
            ]} />
            <PanelSwitch id="bottom" options={[
              { key: "assembler", label: t("panel.assembler"), render: PANELS.assembler },
              { key: "process", label: t("panel.process"), render: PANELS.process },
              { key: "loader", label: t("panel.loader"), render: PANELS.loader },
            ]} />
          </div>
        </main>
      )}
      <StatusBar />
    </div>
  );
}
