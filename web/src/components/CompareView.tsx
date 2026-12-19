import { useEffect, useState } from "react";
import type { MessageKey } from "../i18n";
import { type CompareProgram, pick } from "../lessons/types";
import type { Measurement } from "../sim/types";
import { useStore } from "../store";
import { useT } from "./useT";

const ISA_NAMES: Record<string, string> = { sic: "SIC", sicxe: "SIC/XE", rv32i: "RISC-V" };

const METRICS: { key: keyof Measurement; label: MessageKey }[] = [
  { key: "instructions", label: "compare.instructions" },
  { key: "static_instructions", label: "compare.static" },
  { key: "code_bytes", label: "compare.codeBytes" },
  { key: "fetch_bytes", label: "compare.fetchBytes" },
  { key: "data_reads", label: "compare.dataReads" },
  { key: "data_writes", label: "compare.dataWrites" },
];

/** Runs each program in a fresh machine and shows the costs side by side. */
export function CompareView({ programs }: { programs: CompareProgram[] }) {
  const t = useT();
  const lang = useStore((s) => s.lang);
  const compare = useStore((s) => s.compare);
  const [results, setResults] = useState<Measurement[] | null>(null);
  const [shown, setShown] = useState<number | null>(null);

  useEffect(() => {
    let live = true;
    setResults(null);
    compare(programs.map(({ isa, source, input }) => ({ isa, source, input }))).then((r) => live && setResults(r));
    return () => {
      live = false;
    };
  }, [programs, compare]);

  const name = (i: number) => (programs[i].label ? pick(programs[i].label!, lang) : ISA_NAMES[programs[i].isa] ?? programs[i].isa);

  if (!results) return <p className="muted"><span className="spinner" /> {t("compare.running")}</p>;
  return (
    <div className="step-extra compare" data-testid="compare">
      <table className="compare-table">
        <thead>
          <tr><th />{programs.map((_, i) => <th key={i}>{name(i)}</th>)}</tr>
        </thead>
        <tbody>
          {METRICS.map(({ key, label }) => {
            const values = results.map((r) => (r[key] as number | undefined) ?? 0);
            const max = Math.max(1, ...values);
            return (
              <tr key={key} data-testid={`compare-${key}`}>
                <th>{t(label)}</th>
                {values.map((v, i) => (
                  <td key={i}>
                    <div className="bar" style={{ width: `${(100 * v) / max}%` }} />
                    <span className="mono">{v}</span>
                  </td>
                ))}
              </tr>
            );
          })}
          <tr>
            <th>{t("compare.output")}</th>
            {results.map((r, i) => <td key={i} className="mono">{r.ok ? r.output || "—" : t("compare.failed")}</td>)}
          </tr>
        </tbody>
      </table>
      {results.some((r) => !r.ok || r.error || !r.finished) && <p className="feedback bad">{t("compare.problem")}</p>}
      <div className="compare-sources">
        {programs.map((_, i) => (
          <button key={i} className={shown === i ? "on" : ""} onClick={() => setShown(shown === i ? null : i)}>
            {t("compare.source", { name: name(i) })}
          </button>
        ))}
      </div>
      {shown !== null && <pre className="mono compare-code">{programs[shown].source}</pre>}
      {shown !== null && results[shown]?.mnemonics && (
        <p className="small muted">
          {t("compare.mix")}:{" "}
          {Object.entries(results[shown].mnemonics!).map(([m, n]) => `${m} ×${n}`).join(", ")}
        </p>
      )}
    </div>
  );
}
