import { Fragment, useEffect, useRef } from "react";
import { hex } from "../sim/format";
import type { PipeRecord, PipelineView as Pipe, Stage } from "../sim/types";
import { useStore } from "../store";
import { useT } from "./useT";

const STAGES: Stage[] = ["IF", "ID", "EX", "MEM", "WB"];
const MAX_COLUMNS = 16;

/** What a row shows in one cycle: a stage, a stall (the instruction is held), or nothing. */
function cellAt(r: PipeRecord, cycle: number): { stage: Stage; stall: boolean } | null {
  for (const stage of STAGES) if (r.cycles[stage] === cycle) return { stage, stall: false };
  const { IF, ID, EX } = r.cycles;
  if (IF !== undefined && ID !== undefined && cycle > IF && cycle < ID) return { stage: "IF", stall: true };
  if (ID !== undefined && EX !== undefined && cycle > ID && cycle < EX) return { stage: "ID", stall: true };
  const { MEM, WB } = r.cycles;
  if (MEM !== undefined && WB !== undefined && cycle > MEM && cycle < WB) return { stage: "MEM", stall: true };
  return null;
}

const lastCycle = (r: PipeRecord) => Math.max(...Object.values(r.cycles).map((c) => c ?? 0));

const COUNTER_KEYS = ["predictor.strongNot", "predictor.weakNot", "predictor.weakTaken", "predictor.strongTaken"] as const;

function PredictorState({ kind, state }: { kind: Pipe["predictor"]; state: number | null }) {
  const t = useT();
  if (state === null || state === undefined) return <>—</>;
  if (kind === "2bit") return <>{state.toString(2).padStart(2, "0")} {t(COUNTER_KEYS[state])}</>;
  if (kind === "1bit") return <>{state} {t(state ? "pipeline.taken" : "pipeline.notTaken")}</>;
  return <>{state}</>;
}

export function PipelineView() {
  const t = useT();
  const pipe = useStore((s) => s.view?.pipeline);
  const stats = useStore((s) => s.view?.stats);
  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Keep the newest cycle in sight, as a logic analyser would.
    if (scroller.current) scroller.current.scrollLeft = scroller.current.scrollWidth;
  }, [pipe?.cycle]);

  if (!pipe) {
    return (
      <section className="panel pipeline" data-testid="pipeline">
        <header><h2>{t("panel.pipeline")}</h2></header>
        <p className="muted">{t("pipeline.none")}</p>
      </section>
    );
  }
  const rows = pipe.records;
  const end = rows.length ? Math.max(...rows.map(lastCycle)) : 0;
  const start = rows.length ? Math.max(Math.min(...rows.map((r) => r.cycles.IF ?? end)), end - MAX_COLUMNS + 1) : 1;
  const cycles = Array.from({ length: Math.max(0, end - start + 1) }, (_, i) => start + i);
  const c = pipe.counters;

  return (
    <section className="panel pipeline" data-testid="pipeline">
      <header>
        <h2>{t("panel.pipeline")}</h2>
        <span className="muted small">
          {t("pipeline.cpi")} <b data-testid="cpi">{stats?.cpi ? stats.cpi.toFixed(2) : "—"}</b>
          {" · "}{t("pipeline.forwarding")}: {pipe.forwarding ? "✓" : "✗"}
          {" · "}{t(`predictor.${pipe.predictor}`)}
        </span>
      </header>
      {rows.length === 0 ? (
        <p className="muted">{t("pipeline.empty")}</p>
      ) : (
        <div className="pipe-scroll" ref={scroller}>
          <table className="pipe-grid mono" data-testid="pipe-grid">
            <thead>
              <tr>
                <th className="pipe-inst">{t("pipeline.cycle")}</th>
                {cycles.map((cy) => <th key={cy} className={cy === pipe.cycle ? "now" : ""}>{cy}</th>)}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i} className={r.flushed ? "flushed" : ""} data-testid={r.flushed ? "pipe-flushed" : "pipe-row"}>
                  <td className="pipe-inst" title={hex(r.pc, 4)}>
                    <span className="muted">{r.seq !== null ? `#${r.seq}` : "✕"}</span> {r.text}
                    <RowNotes r={r} />
                  </td>
                  {cycles.map((cy) => {
                    const cell = cellAt(r, cy);
                    return (
                      <td key={cy} className={cell ? `st st-${cell.stage}${cell.stall ? " stall" : ""}` : ""}>
                        {cell ? (cell.stall ? "·" : cell.stage) : ""}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="small muted" data-testid="pipe-counters">
        {t("pipeline.counters", {
          stalls: c.stall_cycles, forwards: c.forwards, branches: c.branches, mispredicts: c.mispredicts, flushed: c.flushed,
        })}
      </p>
      <p className="small muted">{t("pipeline.legend")}</p>
      <p className="small muted">{t("pipeline.legend2")}</p>
      {pipe.table.length > 0 && pipe.predictor !== "not_taken" && (
        <table className="pipe-table mono" data-testid="predictor-table">
          <caption>{t("pipeline.table")}</caption>
          <thead><tr><th>PC</th><th>{t("pipeline.state")}</th><th>{t("pipeline.target")}</th></tr></thead>
          <tbody>
            {pipe.table.map((e) => (
              <tr key={e.pc}><td>{hex(e.pc, 4)}</td><td><PredictorState kind={pipe.predictor} state={e.state} /></td>
                <td>{e.target !== null ? hex(e.target, 4) : "—"}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

/** Short badges after the instruction; the full explanation is in each badge's tooltip. */
function RowNotes({ r }: { r: PipeRecord }) {
  const t = useT();
  // Both operands may come from the same producer: show each forwarded value once.
  const forwards = r.forwards.filter((f, i) => r.forwards.findIndex((g) => g.reg === f.reg && g.from === f.from) === i);
  return (
    <span className="pipe-notes">
      {r.hazard && (
        <span className="badge warn" title={t(r.hazard === "load-use" ? "pipeline.loadUse" : "pipeline.raw")}>
          {r.hazard === "load-use" ? "load-use" : "RAW"}
        </span>
      )}
      {forwards.map((f, i) => (
        <Fragment key={i}>
          <span className="badge fwd" title={t("pipeline.forward", { reg: f.reg, from: f.from, path: f.path })}>
            {f.reg}←#{f.from}
          </span>
        </Fragment>
      ))}
      {!!r.mem_stall && <span className="badge bad" title={t("pipeline.memStall", { n: r.mem_stall })}>D$ ✗</span>}
      {r.control && (
        <span className={`badge ${r.control.mispredict ? "bad" : "ok"}`}
          title={`${t(r.control.taken ? "pipeline.taken" : "pipeline.notTaken")} · ${t(r.control.mispredict ? "pipeline.mispredict" : "pipeline.predicted")}`}>
          {r.control.taken ? "T" : "N"} {r.control.mispredict ? "✗" : "✓"}
        </span>
      )}
    </span>
  );
}
