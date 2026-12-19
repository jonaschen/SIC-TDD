import { useEffect, useState } from "react";
import { hex } from "../sim/format";
import type { LoadStep } from "../sim/types";
import { useStore, useAddrWidth } from "../store";
import { useT } from "./useT";

export function LoaderView() {
  const t = useT();
  const aw = useAddrWidth();
  const { assembly, load, dirty, relocate, setMemoryFocus } = useStore();
  const [k, setK] = useState(0);
  const [address, setAddress] = useState("");
  const steps = load?.steps ?? [];
  const step: LoadStep | undefined = steps[Math.min(k, steps.length - 1)];

  useEffect(() => setK(0), [load]);
  useEffect(() => {
    if (step?.kind === "T" && step.address !== null) setMemoryFocus({ start: step.address, length: step.length, tone: "load" });
    else if (step?.kind === "M" && step.address !== null) setMemoryFocus({ start: step.address, length: step.length, tone: "modify" });
    else setMemoryFocus(null);
  }, [step, setMemoryFocus]);
  useEffect(() => () => setMemoryFocus(null), [setMemoryFocus]);

  const explain = (s: LoadStep): string => {
    if (!load) return "";
    switch (s.kind) {
      case "H":
        return t("loader.H", { name: s.name, start: hex(load.start, aw), length: hex(s.length, aw), at: hex(load.load_address, aw), offset: hex(load.offset, aw) });
      case "T":
        return t("loader.T", { length: s.length, address: hex(s.address ?? 0, aw) });
      case "M":
        return t("loader.M", { address: hex(s.address ?? 0, aw), offset: hex(load.offset, aw), before: s.before, after: s.after });
      case "E":
        return t("loader.E", { pc: hex(s.pc ?? 0, aw) });
    }
  };

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const value = parseInt(address, 16);
    if (!Number.isNaN(value)) relocate(value);
  };

  return (
    <section className="panel loader" data-testid="loader">
      <header>
        <h2>{t("panel.loader")}</h2>
        <form className="goto" onSubmit={submit}>
          <label className="small">{t("loader.address")}</label>
          <input className="mono" value={address} onChange={(e) => setAddress(e.target.value)} size={6}
            placeholder={load ? hex(load.load_address, aw) : ""} aria-label={t("loader.address")} data-testid="load-address" />
          <button type="submit" disabled={!assembly?.ok || dirty}>{t("loader.load")}</button>
          <button type="button" className="link" onClick={() => { setAddress(""); relocate(null); }} disabled={!assembly?.ok || dirty}>
            {t("loader.asAssembled")}
          </button>
        </form>
      </header>
      {!load || !step ? (
        <p className="muted">{t("asm.notYet")}</p>
      ) : (
        <div className="loader-body">
          {load.offset !== 0 && !assembly?.relocatable && <p className="feedback bad small">{t("loader.notRelocatable")}</p>}
          <div className="stepper">
            <button onClick={() => setK(Math.max(0, k - 1))} disabled={k === 0} data-testid="loader-prev">◀</button>
            <span className="small">{t("loader.record", { n: k + 1, total: steps.length })}</span>
            <button onClick={() => setK(Math.min(steps.length - 1, k + 1))} disabled={k >= steps.length - 1} data-testid="loader-next">▶</button>
          </div>
          <pre className="records">
            {steps.map((s, i) => (
              <div key={i} className={`${i === k ? "current" : ""} rec-${s.kind}`} onClick={() => setK(i)}>
                <RecordText step={s} />
              </div>
            ))}
          </pre>
          <p className="loader-explain" data-testid="loader-explain">{explain(step)}</p>
          <p className="muted small">{t("loader.memoryNote")}</p>
        </div>
      )}
    </section>
  );
}

/** A record with its fields set apart, as in Beck's figures (H^COPY^001000^00107A). */
function RecordText({ step }: { step: LoadStep }) {
  const r = step.text;
  const parts: string[] =
    step.kind === "H" ? [r[0], r.slice(1, 7), r.slice(7, 13), r.slice(13)]
    : step.kind === "T" ? [r[0], r.slice(1, 7), r.slice(7, 9), r.slice(9)]
    : step.kind === "M" ? [r[0], r.slice(1, 7), r.slice(7, 9), r.slice(9)].filter(Boolean)
    : [r[0], r.slice(1)];
  return <>{parts.map((p, i) => <span key={i} className={`f f${i}`}>{p}</span>)}</>;
}
