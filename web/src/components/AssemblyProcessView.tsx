import { useEffect, useMemo, useState } from "react";
import { hex } from "../sim/format";
import { useStore, useAddrWidth } from "../store";
import { frameAt, frameCount } from "../viz/assemblerReplay";
import { useT } from "./useT";

export function AssemblyProcessView() {
  const t = useT();
  const aw = useAddrWidth();
  const assembly = useStore((s) => s.assembly);
  const process = assembly?.ok ? assembly.process : undefined;
  const total = process ? frameCount(process) : 0;
  const [k, setK] = useState(0);
  const [playing, setPlaying] = useState(false);

  useEffect(() => { setK(0); setPlaying(false); }, [process]);
  useEffect(() => {
    if (!playing) return;
    if (k >= total - 1) { setPlaying(false); return; }
    const timer = setTimeout(() => setK((v) => v + 1), 450);
    return () => clearTimeout(timer);
  }, [playing, k, total]);

  const frame = useMemo(() => (process ? frameAt(process, k) : null), [process, k]);

  return (
    <section className="panel process" data-testid="process">
      <header>
        <h2>{t("panel.process")}</h2>
        {process && (
          <div className="stepper">
            <button onClick={() => setK(0)} title={t("process.first")}>⏮</button>
            <button onClick={() => setK(Math.max(0, k - 1))} data-testid="process-prev">◀</button>
            <button onClick={() => setPlaying(!playing)}>{playing ? "⏸" : "▶︎"}</button>
            <button onClick={() => setK(Math.min(total - 1, k + 1))} data-testid="process-next">▶</button>
            <button onClick={() => setK(total - 1)} title={t("process.last")}>⏭</button>
            <button onClick={() => setK(process.pass1.length)} data-testid="process-pass2">{t("process.toPass2")}</button>
          </div>
        )}
      </header>
      {!process || !frame || !assembly ? (
        <p className="muted">{assembly && !assembly.ok ? t("process.fixErrors") : t("asm.notYet")}</p>
      ) : (
        <div className="process-body">
          <div className={`pass-banner pass${frame.pass}`} data-testid="process-banner">
            <b>{frame.pass === 1 ? t("process.pass1") : t("process.pass2")}</b>
            <span>{t("process.lineOf", { n: frame.index + 1, total: frame.pass === 1 ? process.pass1.length : process.pass2.length })}</span>
            {frame.pass === 1 && frame.locctr !== null && (
              <span className="mono" data-testid="locctr">LOCCTR = {hex(frame.locctr, aw)}{frame.size ? ` → ${hex(frame.locctr + frame.size, aw)}` : ""}</span>
            )}
          </div>
          <div className="process-grid">
            <div className="process-source-wrap">
            <table className="listing mono process-source">
              <thead><tr><th>#</th><th>LOC</th><th colSpan={3}>{t("process.source")}</th>{frame.pass === 2 && <th>{t("process.objectCode")}</th>}</tr></thead>
              <tbody>
                {assembly.listing.map((line) => {
                  const done = frame.pass === 2 || line.lineno <= frame.line;
                  return (
                    <tr key={line.lineno} className={line.lineno === frame.line ? "current" : done ? "" : "pending"}>
                      <td className="muted">{line.lineno}</td>
                      <td>{done && line.address !== null ? hex(line.address, aw) : ""}</td>
                      <td>{line.label ?? ""}</td>
                      <td>{line.mnemonic ?? ""}</td>
                      <td>{line.operand ?? ""}</td>
                      {frame.pass === 2 && <td className="code">{frame.code.get(line.lineno) ?? ""}</td>}
                    </tr>
                  );
                })}
              </tbody>
            </table>
            </div>
            <div className="process-side">
              <h3>SYMTAB</h3>
              <table className="listing mono" data-testid="process-symtab">
                <tbody>
                  {frame.symbols.map(([name, address]) => (
                    <tr key={name} className={name === frame.newSymbol ? "new" : ""}><td>{name}</td><td>{hex(address, aw)}</td></tr>
                  ))}
                </tbody>
              </table>
              {frame.pass === 2 && (
                <>
                  <h3>{t("process.objectProgram")}</h3>
                  <pre className="records" data-testid="process-records">
                    {frame.records.map((r, i) => (
                      <div key={i} className={i === frame.currentRecord ? "current" : ""}>{r}</div>
                    ))}
                  </pre>
                </>
              )}
            </div>
          </div>
          <p className="muted small">{frame.pass === 1 ? t("process.pass1Hint") : t("process.pass2Hint")}</p>
        </div>
      )}
    </section>
  );
}
