import { conditionCode, formatValue, type Radix } from "../sim/format";
import { useStore } from "../store";
import { useT } from "./useT";

const RADIXES: Radix[] = ["hex", "dec", "bin"];
const SIC_REGISTERS = ["A", "X", "L", "PC", "SW"];

export function Registers() {
  const t = useT();
  const { view, hello, radix, setRadix, changedRegs } = useStore();
  const specs = hello?.describe.isa.registers.filter((r) => SIC_REGISTERS.includes(r.name)) ?? [];

  return (
    <section className="panel registers" data-testid="registers">
      <header>
        <h2>{t("panel.registers")}</h2>
        <div className="seg">
          {RADIXES.map((r) => (
            <button key={r} className={r === radix ? "on" : ""} onClick={() => setRadix(r)}>{r}</button>
          ))}
        </div>
      </header>
      <table>
        <tbody>
          {specs.map((spec) => {
            const value = view?.registers[spec.name] ?? 0;
            return (
              <tr key={spec.name} className={changedRegs.has(spec.name) ? "changed" : ""} title={spec.description}
                data-testid={`reg-${spec.name}`}>
                <th>{spec.name}</th>
                <td className="mono">{formatValue(value, spec.width, radix)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {view && (
        <div className="flags">
          <span>{t("registers.cc")}: <b className="mono" data-testid="cc">{conditionCode(view.registers.SW)}</b></span>
          <span>{t("registers.mode")}: <b>{view.registers.SW & 0x40 ? t("registers.user") : t("registers.supervisor")}</b></span>
        </div>
      )}
    </section>
  );
}
