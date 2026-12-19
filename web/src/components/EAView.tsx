import { hex } from "../sim/format";
import type { Explain } from "../sim/types";
import { useStore } from "../store";
import { useT } from "./useT";

interface Field {
  name: string;
  bits: string;
  kind: "op" | "flag" | "addr";
}

const bin = (value: number, width: number) => (value >>> 0).toString(2).padStart(width, "0").slice(-width);

const bits = (raw: number, hi: number, lo: number) => bin(raw >>> lo, hi - lo + 1);

/** RISC-V: the 32-bit word in the layout of its format (immediates are scattered on purpose). */
function rvFields(raw: number, fmt: string): Field[] {
  const op: Field = { name: "opcode", bits: bits(raw, 6, 0), kind: "op" };
  const rd: Field = { name: "rd", bits: bits(raw, 11, 7), kind: "flag" };
  const f3: Field = { name: "funct3", bits: bits(raw, 14, 12), kind: "op" };
  const rs1: Field = { name: "rs1", bits: bits(raw, 19, 15), kind: "flag" };
  const rs2: Field = { name: "rs2", bits: bits(raw, 24, 20), kind: "flag" };
  const imm = (name: string, hi: number, lo: number): Field => ({ name, bits: bits(raw, hi, lo), kind: "addr" });
  switch (fmt) {
    case "R":
      return [{ name: "funct7", bits: bits(raw, 31, 25), kind: "op" }, rs2, rs1, f3, rd, op];
    case "I":
      return [imm("imm[11:0]", 31, 20), rs1, f3, rd, op];
    case "S":
      return [imm("imm[11:5]", 31, 25), rs2, rs1, f3, imm("imm[4:0]", 11, 7), op];
    case "B":
      return [imm("imm[12|10:5]", 31, 25), rs2, rs1, f3, imm("imm[4:1|11]", 11, 7), op];
    case "U":
      return [imm("imm[31:12]", 31, 12), rd, op];
    default:
      return [imm("imm[20|10:1|11|19:12]", 31, 12), rd, op];
  }
}

/** Split the instruction word into its named bit fields. */
function bitFields(e: Explain): Field[] {
  const raw = parseInt(e.raw, 16);
  if (e.rv_format) return rvFields(raw, e.rv_format);
  const f = e.fields;
  if (f.format === 1) return [{ name: "opcode", bits: bin(raw, 8), kind: "op" }];
  if (f.format === 2) {
    return [
      { name: "opcode", bits: bin(raw >> 8, 8), kind: "op" },
      { name: "r1", bits: bin(raw >> 4, 4), kind: "addr" },
      { name: "r2", bits: bin(raw, 4), kind: "addr" },
    ];
  }
  if (e.sic) {
    return [
      { name: "opcode", bits: bin(raw >> 16, 8), kind: "op" },
      { name: "x", bits: bin(raw >> 15, 1), kind: "flag" },
      { name: "address", bits: bin(raw, 15), kind: "addr" },
    ];
  }
  const four = f.format === 4;
  const top = four ? raw >>> 8 : raw; // the first 24 bits
  return [
    { name: "opcode", bits: bin(top >> 18, 6), kind: "op" },
    ...["n", "i", "x", "b", "p", "e"].map((name, k) => ({ name, bits: bin(top >> (17 - k), 1), kind: "flag" as const })),
    four ? { name: "address", bits: bin(raw, 20), kind: "addr" } : { name: "disp", bits: bin(raw, 12), kind: "addr" },
  ];
}

/** Jumps use TA as the new PC; they have no memory operand to show. */
const JUMPS = new Set(["J", "JEQ", "JGT", "JLT", "JSUB", "jal", "jalr"]);

const signedHex = (v: number, digits: number) => (v < 0 ? `−${hex(-v, digits)}` : hex(v, digits));

export function EAView() {
  const t = useT();
  const next = useStore((s) => s.view?.next ?? null);
  const width = useStore((s) => (s.hello?.describe.isa.memory.size ?? 0) > 0x8000 ? 5 : 4);

  return (
    <section className="panel ea" data-testid="ea">
      <header>
        <h2>{t("panel.ea")}</h2>
        {next && <span className="muted small">{t("ea.next", { pc: hex(next.pc, width) })}</span>}
      </header>
      {!next || !next.mnemonic ? (
        <p className="muted">{t("ea.none")}</p>
      ) : (
        <div className="ea-body">
          <div className="ea-inst mono">
            <b>{next.text}</b> <span className="muted">{next.raw}</span>
            {next.fields.format && <span className="tag">{t("ea.format", { n: next.fields.format })}</span>}
          </div>
          <div className="bitfields mono" data-testid="ea-bits">
            {bitFields(next).map((field) => (
              <div key={field.name} className={`bitfield ${field.kind} ${field.kind === "flag" && field.bits === "1" ? "on" : ""}`}>
                <span className="bits">{field.bits}</span>
                <span className="name">{field.name}</span>
              </div>
            ))}
          </div>
          {next.rv_format ? (
            <RiscvExplain next={next} width={width} />
          ) : next.fields.format === 2 ? (
            <p>{t("ea.registers", { r1: next.fields.r1, r2: next.fields.r2 })}</p>
          ) : next.ta === undefined ? (
            <p className="muted">{t("ea.noOperand")}</p>
          ) : (
            <>
              <ul className="ea-explain">
                <li>{next.sic ? t("ea.mode.sic") : t(`ea.mode.${next.mode ?? "simple"}`)}</li>
                {!next.sic && <li>{next.fields.format === 4 ? t("ea.base.format4") : t(`ea.base.${next.base ?? "direct"}`)}</li>}
              </ul>
              <div className="ea-formula mono" data-testid="ea-formula">
                <span className="muted">{t("ea.formula")} = </span>
                {next.terms?.map((term, i) => (
                  <span key={i} className="term">
                    {i > 0 && " + "}
                    <span className="term-name">{term.name}</span> {signedHex(term.value, term.name === "disp" ? 3 : width)}
                  </span>
                ))}
                <span> = <b data-testid="ea-ta">{hex(next.ta, width)}</b></span>
              </div>
              {next.indirect_address !== undefined && (
                <div className="mono">M[{hex(next.ta, width)}] → {t("ea.operandAt")} <b>{hex(next.indirect_address, width)}</b></div>
              )}
              {next.value !== undefined && !JUMPS.has(next.mnemonic) && (
                <div className="mono" data-testid="ea-value">
                  {t("ea.value")} = <b>{hex(next.value, 6)}</b>
                  {next.mode !== "immediate" && next.operand_address !== undefined && <span className="muted"> (M[{hex(next.operand_address, width)}])</span>}
                </div>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}

type RvKind = "alu" | "load" | "store" | "branch" | "jump" | "upper";
const RV_KIND: Record<string, RvKind> = { R: "alu", I: "alu", S: "store", B: "branch", U: "upper", J: "jump" };

function RiscvExplain({ next, width }: { next: Explain; width: number }) {
  const t = useT();
  const m = next.mnemonic ?? "";
  const kind: RvKind = /^l[bhw]u?$/.test(m) ? "load" : m === "jalr" ? "jump" : RV_KIND[next.rv_format ?? "R"];
  return (
    <>
      <ul className="ea-explain"><li>{t(`ea.rv.${kind}`)}</li></ul>
      {next.ta !== undefined && next.terms && (
        <div className="ea-formula mono" data-testid="ea-formula">
          <span className="muted">{t(kind === "branch" || kind === "jump" ? "ea.rv.target" : "ea.rv.address")} = </span>
          {next.terms.map((term, i) => (
            <span key={i} className="term">
              {i > 0 && " + "}
              <span className="term-name">{term.name}</span> {signedHex(term.value, width)}
            </span>
          ))}
          <span> = <b data-testid="ea-ta">{hex(next.ta, width)}</b></span>
        </div>
      )}
      {next.value !== undefined && (
        <div className="mono" data-testid="ea-value">{t("ea.value")} = <b>{hex(next.value, 8)}</b></div>
      )}
    </>
  );
}
