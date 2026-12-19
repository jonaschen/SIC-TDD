import { useEffect, useMemo } from "react";
import { AssemblerPanel } from "./components/AssemblerPanel";
import { ConsolePanel } from "./components/ConsolePanel";
import { Editor } from "./components/Editor";
import { MemoryView } from "./components/MemoryView";
import { Registers } from "./components/Registers";
import { StatusBar } from "./components/StatusBar";
import { Toolbar } from "./components/Toolbar";
import { useT } from "./components/useT";
import { addressToLine } from "./sim/lines";
import { useStore } from "./store";

export function App() {
  const t = useT();
  const s = useStore();

  useEffect(() => {
    document.documentElement.lang = s.lang;
    s.init();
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

  const lineOf = useMemo(() => (s.assembly?.ok ? addressToLine(s.assembly.listing) : new Map<number, number>()), [s.assembly]);
  const pcLine = s.view && !s.dirty ? lineOf.get(s.view.pc) ?? null : null;

  return (
    <div className="app">
      <header className="topbar">
        <h1>{t("app.title")} <small>{t("app.subtitle")}</small></h1>
        <span className="grow" />
        <button className="link" onClick={() => s.setLang(s.lang === "zh-TW" ? "en" : "zh-TW")}>{t("lang.switch")}</button>
      </header>
      <Toolbar />
      {s.phase !== "ready" && (
        <div className={`banner ${s.phase}`} data-testid="banner">
          {s.phase === "loading" && <span className="spinner" />}
          {t(s.status.key)}{s.status.detail ? `: ${s.status.detail}` : ""}
        </div>
      )}
      <main className="workspace">
        <div className="col-editor">
          <Editor
            source={s.source}
            onChange={s.setSource}
            breakpoints={s.breakpointLines}
            onToggleBreakpoint={s.toggleBreakpoint}
            pcLine={pcLine}
            assembly={s.assembly}
          />
          <p className="hint">{t("editor.breakpointHint")} · F10 / Shift+F10 / F5 / Ctrl+Enter</p>
        </div>
        <div className="col-state">
          <Registers />
          <ConsolePanel />
        </div>
        <div className="col-memory">
          <MemoryView />
          <AssemblerPanel />
        </div>
      </main>
      <StatusBar />
    </div>
  );
}
