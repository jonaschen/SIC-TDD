import { useStore } from "../store";
import { useT } from "./useT";

const SPEEDS = [1, 2, 5, 10, 30, 0]; // steps per second; 0 = max

const ISA_NAMES: Record<string, string> = { sic: "SIC", sicxe: "SIC/XE", rv32i: "RISC-V RV32I" };
const ISA_ORDER = ["sic", "sicxe", "rv32i"];
const PREDICTORS = ["not_taken", "taken", "1bit", "2bit"] as const;

/** `sandbox`: also offer the ISA and example program choosers (lessons decide those themselves). */
export function Toolbar({ sandbox = true }: { sandbox?: boolean }) {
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
      {sandbox && <label className="speed">
        {t("toolbar.isa")}
        <select value={s.isa} onChange={(e) => s.setIsa(e.target.value, true)} disabled={!ready || busy} data-testid="isa">
          {[...(s.hello?.isas ?? ["sic"])].sort((a, b) => ISA_ORDER.indexOf(a) - ISA_ORDER.indexOf(b)).map((id) => <option key={id} value={id}>{ISA_NAMES[id] ?? id}</option>)}
        </select>
      </label>}
      {sandbox && <label className="speed">
        {t("toolbar.microarch")}
        <select value={s.microarch.id} disabled={!ready || busy} data-testid="microarch"
          onChange={(e) => {
            const cache = s.microarch.options.cache ? { cache: s.microarch.options.cache } : {};
            const pipeline = e.target.value === "pipe5" ? { forwarding: true, predictor: "not_taken" as const } : {};
            void s.setMicroarch(e.target.value, { ...pipeline, ...cache }, true);
          }}>
          <option value="functional">{t("microarch.functional")}</option>
          <option value="pipe5">{t("microarch.pipe5")}</option>
        </select>
      </label>}
      {sandbox && s.microarch.id === "pipe5" && <>
        <label className="check">
          <input type="checkbox" checked={s.microarch.options.forwarding ?? true} disabled={!ready || busy} data-testid="forwarding"
            onChange={(e) => s.setMicroarch("pipe5", { ...s.microarch.options, forwarding: e.target.checked }, true)} />
          {t("pipeline.forwarding")}
        </label>
        <select value={s.microarch.options.predictor ?? "not_taken"} disabled={!ready || busy} data-testid="predictor"
          aria-label={t("pipeline.predictor")}
          onChange={(e) => s.setMicroarch("pipe5", { ...s.microarch.options, predictor: e.target.value as (typeof PREDICTORS)[number] }, true)}>
          {PREDICTORS.map((p) => <option key={p} value={p}>{t(`predictor.${p}`)}</option>)}
        </select>
      </>}
      {sandbox && <label className="speed">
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
