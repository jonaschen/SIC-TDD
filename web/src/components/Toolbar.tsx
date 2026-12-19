import { useStore } from "../store";
import { useT } from "./useT";

const SPEEDS = [1, 2, 5, 10, 30, 0]; // steps per second; 0 = max

export function Toolbar({ examples = true }: { examples?: boolean }) {
  const t = useT();
  const s = useStore();
  const ready = s.phase === "ready";
  const loaded = ready && !!s.assembly?.ok;
  const busy = s.running;

  return (
    <div className="toolbar" role="toolbar">
      <button className="primary" onClick={s.assemble} disabled={!ready || busy} data-testid="assemble"
        title="Ctrl+Enter">
        ⚙ {t("toolbar.assemble")}
      </button>
      <span className="sep" />
      <button onClick={s.reset} disabled={!loaded} data-testid="reset">⟲ {t("toolbar.reset")}</button>
      <button onClick={s.undo} disabled={!loaded || busy || !s.view?.can_undo} data-testid="undo" title="Shift+F10">
        ◀ {t("toolbar.undo")}
      </button>
      <button onClick={s.step} disabled={!loaded || busy} data-testid="step" title="F10">
        ▶ {t("toolbar.step")}
      </button>
      {busy ? (
        <button className="danger" onClick={s.stop} data-testid="stop">■ {t("toolbar.stop")}</button>
      ) : (
        <button onClick={s.run} disabled={!loaded} data-testid="run" title="F5">⏩ {t("toolbar.run")}</button>
      )}
      <label className="speed">
        {t("toolbar.speed")}
        <select value={s.speed} onChange={(e) => s.setSpeed(Number(e.target.value))} data-testid="speed">
          {SPEEDS.map((v) => (
            <option key={v} value={v}>{v === 0 ? t("toolbar.speedMax") : `${v}/s`}</option>
          ))}
        </select>
      </label>
      {s.speed === 0 && (
        <label className="check" title={t("toolbar.fast")}>
          <input type="checkbox" checked={s.fast} onChange={(e) => s.setFast(e.target.checked)} />
          {t("toolbar.fast")}
        </label>
      )}
      <span className="grow" />
      {examples && <label className="speed">
        {t("toolbar.example")}
        <select value="" onChange={(e) => e.target.value && s.loadExample(e.target.value)} disabled={!ready || busy}
          data-testid="examples">
          <option value="">—</option>
          {s.examples.map((name) => <option key={name} value={name}>{name}</option>)}
        </select>
      </label>}
    </div>
  );
}
