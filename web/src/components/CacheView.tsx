import { hex } from "../sim/format";
import type { CacheAccess, CacheConfig, CacheView as Cache } from "../sim/types";
import { useAddrWidth, useStore } from "../store";
import { useT } from "./useT";

const MAX_SETS = 64; // rows shown; bigger caches show the sets around the last access

export const DEFAULT_CACHE: CacheConfig = {
  size: 64, block: 16, ways: 1, policy: "lru", write_policy: "write-back", miss_penalty: 10,
};

/** The data cache: address split, sets × ways with tags and valid / dirty bits, 3C counters. */
export function CacheView({ editable = false }: { editable?: boolean }) {
  const t = useT();
  const cache = useStore((s) => s.view?.cache);
  const choice = useStore((s) => s.microarch);
  const setMicroarch = useStore((s) => s.setMicroarch);
  const busy = useStore((s) => s.running || s.phase !== "ready");

  const configure = (config: CacheConfig | undefined) => {
    const options = { ...choice.options };
    if (config) options.cache = config;
    else delete options.cache;
    void setMicroarch(choice.id, options, true);
  };

  return (
    <section className="panel cache" data-testid="cache">
      <header>
        <h2>{t("panel.cache")}</h2>
        {cache && <span className="muted small">{t("cache.hitRate")} <b data-testid="hit-rate">{cache.hit_rate === null ? "—" : `${(cache.hit_rate * 100).toFixed(1)}%`}</b></span>}
        {editable && (
          <label className="check">
            <input type="checkbox" checked={!!choice.options.cache} disabled={busy} data-testid="cache-enable"
              onChange={(e) => configure(e.target.checked ? DEFAULT_CACHE : undefined)} />
            {t("cache.enable")}
          </label>
        )}
      </header>
      {editable && choice.options.cache && <ConfigForm config={{ ...DEFAULT_CACHE, ...choice.options.cache }} disabled={busy} onChange={configure} />}
      {!cache ? <p className="muted">{t(editable ? "cache.noneSandbox" : "cache.none")}</p> : <CacheBody cache={cache} />}
    </section>
  );
}

function ConfigForm({ config, disabled, onChange }: { config: CacheConfig; disabled: boolean; onChange: (c: CacheConfig) => void }) {
  const t = useT();
  const lines = config.size / config.block;
  const pick = (key: keyof CacheConfig, values: (string | number)[], label: (v: string | number) => string) => (
    <select value={config[key]} disabled={disabled} data-testid={`cache-${key}`} aria-label={t(`cache.cfg.${key}`)}
      onChange={(e) => {
        const raw = e.target.value;
        const next = { ...config, [key]: typeof config[key] === "number" ? Number(raw) : raw } as CacheConfig;
        // Keep the geometry valid: ways cannot exceed the number of lines.
        next.ways = Math.min(next.ways, next.size / next.block);
        onChange(next);
      }}>
      {values.map((v) => <option key={v} value={v}>{label(v)}</option>)}
    </select>
  );
  const wayChoices = [1, 2, 4, 8, 16].filter((w) => w <= lines);
  return (
    <div className="cache-config">
      {pick("size", [32, 64, 128, 256, 512, 1024, 4096], (v) => `${v} B`)}
      {pick("block", [4, 8, 16, 32].filter((b) => b <= config.size), (v) => t("cache.blockOf", { n: v }))}
      {pick("ways", wayChoices, (v) => (v === 1 ? t("cache.direct") : v === lines ? t("cache.full", { n: v }) : t("cache.nWay", { n: v })))}
      {pick("policy", ["lru", "fifo"], (v) => String(v).toUpperCase())}
      {pick("write_policy", ["write-back", "write-through"], (v) => t(v === "write-back" ? "cache.write-back" : "cache.write-through"))}
      {pick("miss_penalty", [0, 5, 10, 20, 50, 100], (v) => t("cache.penalty", { n: v }))}
    </div>
  );
}

function CacheBody({ cache }: { cache: Cache }) {
  const t = useT();
  const aw = useAddrWidth();
  const c = cache.config;
  // This step's accesses; if it made none, the most recent one (so the picture stays put).
  const current = cache.last.length ? cache.last : cache.recent.slice(-1);
  const last = current.at(-1) ?? null;
  const touched = new Map(current.map((a) => [`${a.index}:${a.way}`, a]));
  const counters = cache.counters;
  let first = 0;
  if (c.sets > MAX_SETS && last) first = Math.max(0, Math.min(c.sets - MAX_SETS, last.index - MAX_SETS / 2));
  const shown = cache.sets.slice(first, first + MAX_SETS);

  return (
    <>
      <p className="small muted">
        {c.size} B · {t("cache.blockOf", { n: c.block })} · {c.ways === 1 ? t("cache.direct") : c.ways === c.lines ? t("cache.full", { n: c.ways }) : t("cache.nWay", { n: c.ways })}
        {" · "}{c.sets} {t("cache.sets")} · {c.policy.toUpperCase()} · {t(`cache.${c.write_policy}`)} · {t("cache.penalty", { n: c.miss_penalty })}
      </p>
      {last ? <AddressSplit access={last} bits={aw * 4} offsetBits={c.offset_bits} indexBits={c.index_bits} /> : <p className="muted small">{t("cache.empty")}</p>}
      <div className="cache-scroll">
        <table className="cache-table mono" data-testid="cache-table">
          <thead>
            <tr>
              <th>{t("cache.set")}</th>
              {Array.from({ length: c.ways }, (_, w) => <th key={w} colSpan={3}>{c.ways > 1 ? t("cache.way", { n: w }) : t("cache.line")}</th>)}
            </tr>
            <tr className="sub">
              <th />
              {Array.from({ length: c.ways }, (_, w) => [<th key={`v${w}`}>V</th>, <th key={`d${w}`}>D</th>, <th key={`t${w}`}>{t("cache.tag")} · {t("cache.block")}</th>])}
            </tr>
          </thead>
          <tbody>
            {shown.map((ways, k) => {
              const index = first + k;
              return (
                <tr key={index} className={last?.index === index ? "current" : ""}>
                  <td className="muted">{index}</td>
                  {ways.map((line, w) => {
                    const access = touched.get(`${index}:${w}`);
                    const tone = access ? (access.hit ? "hit" : "miss") : "";
                    return [
                      <td key={`v${w}`} className={tone}>{line.valid ? 1 : 0}</td>,
                      <td key={`d${w}`} className={tone}>{line.valid ? (line.dirty ? 1 : 0) : ""}</td>,
                      <td key={`t${w}`} className={`tagcell ${tone}`} data-testid={access ? "cache-touched" : undefined}>
                        {line.valid ? <>{hex(line.tag, Math.max(1, Math.ceil((aw * 4 - c.offset_bits - c.index_bits) / 4)))} <span className="muted">{hex(line.block ?? 0, aw)}–{hex((line.block ?? 0) + c.block - 1, aw)}</span></> : <span className="muted">—</span>}
                      </td>,
                    ];
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="cache-counters small" data-testid="cache-counters">
        <span>{t("cache.accesses")} <b>{counters.accesses}</b></span>
        <span className="hit">{t("cache.hits")} <b>{counters.hits}</b></span>
        <span className="miss">{t("cache.misses")} <b data-testid="cache-misses">{counters.misses}</b></span>
        <span>({t("cache.compulsory")} {counters.compulsory} · {t("cache.capacity")} {counters.capacity} · {t("cache.conflict")} {counters.conflict})</span>
        {c.write_policy === "write-back" ? <span>{t("cache.writebacks")} <b>{counters.writebacks}</b></span> : <span>{t("cache.memoryWrites")} <b>{counters.memory_writes}</b></span>}
      </div>
      {cache.recent.length > 0 && (
        <ol className="cache-recent mono small" data-testid="cache-recent">
          {cache.recent.slice().reverse().map((a, i) => (
            <li key={i} className={a.hit ? "hit" : "miss"}>
              {a.write ? "W" : "R"} {hex(a.address, aw)} → {t("cache.set")} {a.index} · {a.hit ? t("cache.hit") : t(`cache.${a.miss ?? "miss"}`)}
              {a.evicted !== null && <span className="muted"> · {t("cache.evicts", { block: hex(a.evicted << c.offset_bits, aw) })}{a.writeback ? ` (${t("cache.writeback")})` : ""}</span>}
            </li>
          ))}
        </ol>
      )}
    </>
  );
}

/** The address in binary, split into tag | index | offset, with the outcome. */
function AddressSplit({ access, bits, offsetBits, indexBits }: { access: CacheAccess; bits: number; offsetBits: number; indexBits: number }) {
  const t = useT();
  const binary = access.address.toString(2).padStart(bits, "0");
  const tagBits = bits - offsetBits - indexBits;
  return (
    <div className="addr-split" data-testid="addr-split">
      <div className="mono bits">
        <span className="f-tag" title={t("cache.tag")}>{binary.slice(0, tagBits)}</span>
        {indexBits > 0 && <span className="f-index" title={t("cache.index")}>{binary.slice(tagBits, tagBits + indexBits)}</span>}
        <span className="f-offset" title={t("cache.offset")}>{binary.slice(tagBits + indexBits)}</span>
      </div>
      <div className="small">
        <span className="f-tag">{t("cache.tag")} {access.tag.toString(16).toUpperCase()}</span>
        {indexBits > 0 && <span className="f-index">{t("cache.index")} {access.index}</span>}
        <span className="f-offset">{t("cache.offset")} {access.offset}</span>
        <span className={`badge ${access.hit ? "ok" : "bad"}`} data-testid="cache-outcome">
          {access.write ? t("cache.write") : t("cache.read")} {access.hit ? t("cache.hit") : `${t("cache.miss")} · ${t(`cache.${access.miss ?? "miss"}`)}`}
        </span>
      </div>
    </div>
  );
}
