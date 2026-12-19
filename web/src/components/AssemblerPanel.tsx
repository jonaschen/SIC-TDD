import { useState } from "react";
import { hex } from "../sim/format";
import { useStore, useAddrWidth } from "../store";
import { useT } from "./useT";

type Tab = "errors" | "listing" | "symbols" | "object";

export function AssemblerPanel() {
  const t = useT();
  const aw = useAddrWidth();
  const assembly = useStore((s) => s.assembly);
  const [tab, setTab] = useState<Tab>("listing");
  const current: Tab = assembly && !assembly.ok ? "errors" : tab;

  const tabs: [Tab, string][] = [
    ["errors", `${t("asm.errors")}${assembly?.errors.length ? ` (${assembly.errors.length})` : ""}`],
    ["listing", t("asm.listing")],
    ["symbols", t("asm.symbols")],
    ["object", t("asm.object")],
  ];

  return (
    <section className="panel assembler" data-testid="assembler">
      <header>
        <h2>{t("panel.assembler")}</h2>
        <div className="seg">
          {tabs.map(([id, label]) => (
            <button key={id} className={id === current ? "on" : ""} onClick={() => setTab(id)}>{label}</button>
          ))}
        </div>
      </header>
      <div className="asm-body mono">
        {!assembly && <p className="muted">{t("asm.notYet")}</p>}
        {assembly && current === "errors" && (
          assembly.errors.length === 0 ? <p className="muted">{t("asm.noErrors")}</p> : (
            <ul className="errors" data-testid="asm-errors">
              {assembly.errors.map((e, i) => <li key={i}>L{e.line}: {e.message}</li>)}
            </ul>
          )
        )}
        {assembly && current === "listing" && (
          <table className="listing">
            <tbody>
              {assembly.listing.map((line) => (
                <tr key={line.lineno}>
                  <td className="muted">{line.lineno}</td>
                  <td>{line.address !== null ? hex(line.address, aw) : ""}</td>
                  <td>{line.label ?? ""}</td>
                  <td>{line.mnemonic ?? ""}</td>
                  <td>{line.operand ?? ""}</td>
                  <td className="code">{line.object_code}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {assembly && current === "symbols" && (
          <table className="listing">
            <tbody>
              {Object.entries(assembly.symbols).map(([name, address]) => (
                <tr key={name}><td>{name}</td><td>{hex(address, aw)}</td></tr>
              ))}
            </tbody>
          </table>
        )}
        {assembly && current === "object" && <pre data-testid="object-code">{assembly.object_code}</pre>}
      </div>
    </section>
  );
}
