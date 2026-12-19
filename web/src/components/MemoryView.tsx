import { useEffect, useState } from "react";
import { hex, printable } from "../sim/format";
import { useStore, useAddrWidth } from "../store";
import { useT } from "./useT";

const ROW = 16;
const ROWS = 16;
const PAGE = ROW * ROWS;

export function MemoryView() {
  const t = useT();
  const aw = useAddrWidth();
  const { memory, view, written, assembly, load, memoryFocus } = useStore();
  const offset = load?.offset ?? 0;
  const [base, setBase] = useState(0x1000);
  const [follow, setFollow] = useState(true);
  const [input, setInput] = useState("1000");
  const pc = view?.pc ?? -1;
  const size = memory.length;

  // A focus range (e.g. the record the loader animation is showing) wins over following the PC.
  useEffect(() => {
    if (!memoryFocus) return;
    const { start, length } = memoryFocus;
    if (start < base || start + length > base + PAGE) setBase(Math.max(0, Math.floor(start / ROW) * ROW - ROW));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [memoryFocus]);

  useEffect(() => {
    if (memoryFocus) return;
    if (follow && pc >= 0 && (pc < base || pc >= base + PAGE)) setBase(Math.floor(pc / PAGE) * PAGE);
  }, [follow, pc, base, memoryFocus]);

  const symbolAt = new Map<number, string>();
  for (const [name, address] of Object.entries(assembly?.symbols ?? {})) symbolAt.set(address + offset, name);

  const go = (address: number) => {
    setFollow(false);
    setBase(Math.max(0, Math.min(Math.floor(address / ROW) * ROW, Math.max(0, size - PAGE))));
  };

  const rows = [];
  for (let r = 0; r < ROWS && base + r * ROW < size; r++) {
    const start = base + r * ROW;
    const cells = [];
    const chars = [];
    for (let i = 0; i < ROW; i++) {
      const address = start + i;
      const byte = memory[address] ?? 0;
      const classes = [
        address >= pc && address < pc + 3 ? "pc" : "",
        written.has(address) ? "written" : "",
        symbolAt.has(address) ? "sym" : "",
        memoryFocus && address >= memoryFocus.start && address < memoryFocus.start + memoryFocus.length
          ? `focus ${memoryFocus.tone}`
          : "",
      ].join(" ");
      const title = `${hex(address, aw)}${symbolAt.has(address) ? ` ${symbolAt.get(address)}` : ""} = ${byte}`;
      cells.push(<span key={i} className={`byte ${classes}`} title={title}>{hex(byte, 2)}</span>);
      chars.push(printable(byte));
    }
    rows.push(
      <div key={start} className="mem-row">
        <span className="addr">{hex(start, aw)}</span>
        <span className="bytes">{cells}</span>
        <span className="chars">{chars.join("")}</span>
      </div>,
    );
  }

  return (
    <section className="panel memory" data-testid="memory">
      <header>
        <h2>{t("panel.memory")}</h2>
        <form className="goto" onSubmit={(e) => { e.preventDefault(); go(parseInt(input, 16) || 0); }}>
          <input className="mono" value={input} onChange={(e) => setInput(e.target.value)} size={6} aria-label="address" />
          <button type="submit">{t("memory.goto")}</button>
          <button type="button" onClick={() => go(base - PAGE)}>↑</button>
          <button type="button" onClick={() => go(base + PAGE)}>↓</button>
        </form>
        <label className="check">
          <input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} />
          {t("memory.followPc")}
        </label>
      </header>
      <div className="mem-grid mono">{size ? rows : null}</div>
    </section>
  );
}
