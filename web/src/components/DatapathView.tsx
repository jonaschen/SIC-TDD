import { useMemo } from "react";
import { useCourse } from "../lessons/store";
import { pick } from "../lessons/types";
import { conditionCode, hex } from "../sim/format";
import { useAddrWidth, useStore } from "../store";
import { type DatapathComponent, lit, stepFacts, type StepFacts, wireValue } from "../viz/datapath";
import { useT } from "./useT";

function componentValue(c: DatapathComponent, registers: Record<string, number>, facts: StepFacts | null, aw: number): string {
  if (!c.value) return "";
  if (c.value.startsWith("reg:")) {
    const value = registers[c.value.slice(4)];
    return value === undefined ? "" : hex(value, 6);
  }
  if (c.value === "text") return facts?.text ?? "";
  if (c.value === "ta") return facts?.ta !== null && facts?.ta !== undefined ? hex(facts.ta, aw) : "";
  if (c.value === "cc") return conditionCode(registers.SW ?? 0);
  return "";
}

/** Point halfway along the longest segment, for a wire's value label. */
function labelPoint(points: [number, number][]): [number, number] {
  let best: [number, number] = points[0];
  let longest = -1;
  for (let i = 1; i < points.length; i++) {
    const [x1, y1] = points[i - 1];
    const [x2, y2] = points[i];
    const length = Math.abs(x2 - x1) + Math.abs(y2 - y1);
    if (length > longest) [longest, best] = [length, [(x1 + x2) / 2, (y1 + y2) / 2]];
  }
  return best;
}

export function DatapathView() {
  const t = useT();
  const aw = useAddrWidth();
  const lang = useStore((s) => s.lang);
  const view = useStore((s) => s.view);
  const datapaths = useCourse((s) => s.bundle?.datapaths);
  const datapath = view ? datapaths?.[`${view.isa}-${view.microarch}`] : undefined;
  const facts = useMemo(() => (view ? stepFacts(view.events) : null), [view]);
  const on = useMemo(() => (datapath ? lit(datapath, facts) : new Set<string>()), [datapath, facts]);

  return (
    <section className="panel datapath" data-testid="datapath">
      <header>
        <h2>{t("panel.datapath")}</h2>
        <span className="muted small">{facts ? `${hex(facts.pc, aw)}  ${facts.text}` : t("datapath.idle")}</span>
      </header>
      {!datapath ? (
        <p className="muted">{t("datapath.none")}</p>
      ) : (
        <svg viewBox={`0 0 ${datapath.width} ${datapath.height}`} className="dp" role="img" aria-label={pick(datapath.title, lang)}>
          <defs>
            <marker id="dp-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" className="dp-arrowhead" />
            </marker>
            <marker id="dp-arrow-lit" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" className="dp-arrowhead lit" />
            </marker>
          </defs>
          {datapath.wires.map((w) => (
            <polyline key={w.id} points={w.points.map((p) => p.join(",")).join(" ")} data-wire={w.id}
              className={`dp-wire ${on.has(w.id) ? "lit" : ""}`} markerEnd={`url(#${on.has(w.id) ? "dp-arrow-lit" : "dp-arrow"})`} />
          ))}
          {datapath.components.map((c) => {
            const label = typeof c.label === "string" ? c.label : pick(c.label, lang);
            const value = componentValue(c, view?.registers ?? {}, facts, aw);
            const shape = c.type === "alu"
              ? <polygon points={`${c.x},${c.y} ${c.x + c.w},${c.y + c.h * 0.25} ${c.x + c.w},${c.y + c.h * 0.75} ${c.x},${c.y + c.h} ${c.x},${c.y + c.h * 0.62} ${c.x + c.w * 0.18},${c.y + c.h / 2} ${c.x},${c.y + c.h * 0.38}`} />
              : <rect x={c.x} y={c.y} width={c.w} height={c.h} rx={c.type === "adder" ? 14 : 4} />;
            const tall = c.h > 60;
            return (
              <g key={c.id} className={`dp-comp ${c.type} ${on.has(c.id) ? "lit" : ""}`} data-comp={c.id}>
                {shape}
                <text x={c.x + (c.type === "alu" ? c.w * 0.6 : c.w / 2)} y={tall ? c.y + 20 : value ? c.y + 15 : c.y + c.h / 2 + 5}
                  className="dp-label">{label}</text>
                {value && <text x={c.x + c.w / 2} y={c.y + c.h - 5} className="dp-value">{value}</text>}
              </g>
            );
          })}
          {datapath.wires.map((w) => {
            const value = on.has(w.id) ? wireValue(w.label, facts) : null;
            if (value === null) return null;
            const [x, y] = labelPoint(w.points);
            const text = hex(value, value > 0xffff ? 6 : 4);
            return (
              <g key={`v-${w.id}`} className="dp-tag">
                <rect x={x - text.length * 4 - 4} y={y - 10} width={text.length * 8 + 8} height={18} rx={3} />
                <text x={x} y={y + 4}>{text}</text>
              </g>
            );
          })}
        </svg>
      )}
    </section>
  );
}
