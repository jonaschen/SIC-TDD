// Compiles content/lessons (TOML + Markdown + .asm) into the JSON bundle the
// app loads. Markdown is rendered to HTML here so the browser needs no parser.
// Reference solutions are deliberately left out of the bundle.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { marked } from "marked";
import { parse as parseToml } from "smol-toml";

export const LANGUAGES = ["zh-TW", "en"];
const SECTION = /^##\s+(.*?)\s*\{#([\w-]+)\}\s*$/gm;

/** Split markdown at `## Title {#id}` headings into { id: html }. */
export function parseSections(markdown) {
  const sections = {};
  const matches = [...markdown.matchAll(SECTION)];
  matches.forEach((match, i) => {
    const end = i + 1 < matches.length ? matches[i + 1].index : markdown.length;
    const body = markdown.slice(match.index + match[0].length, end).trim();
    const title = match[1] ? `### ${match[1]}\n\n` : "";
    sections[match[2]] = marked.parse(title + body, { async: false });
  });
  return sections;
}

function localized(sectionsByLang, id) {
  const out = {};
  for (const lang of LANGUAGES) if (sectionsByLang[lang]?.[id]) out[lang] = sectionsByLang[lang][id];
  return out;
}

function compileLesson(dir) {
  const meta = parseToml(readFileSync(join(dir, "lesson.toml"), "utf8"));
  const sections = {};
  for (const lang of LANGUAGES) {
    const file = join(dir, `${lang}.md`);
    if (existsSync(file)) sections[lang] = parseSections(readFileSync(file, "utf8"));
  }
  const read = (name) => readFileSync(join(dir, name), "utf8");
  const text = (id) => (id ? localized(sections, id) : undefined);

  const steps = meta.steps.map((step) => {
    const program = step.program ?? meta.program;
    const out = { type: step.type, text: text(step.section) };
    if (step.type === "watch" || step.type === "predict") out.program = read(program);
    if ((step.type === "read" || step.type === "quiz") && step.program) out.program = read(step.program);
    if (step.type === "watch") out.notes = (step.notes ?? []).map((n) => ({ line: n.line, text: text(n.section) }));
    if (step.type === "predict") Object.assign(out, { stopAtLine: step.stop_at_line, answer: step.answer });
    if (step.type === "quiz") Object.assign(out, { choices: step.choices, answer: step.answer });
    if (step.explain) out.explain = text(step.explain);
    if (step.microarch_options) out.microarchOptions = step.microarch_options;
    if (step.type === "compare") {
      out.programs = step.programs.map((p) => ({ isa: p.isa, label: p.label, source: read(p.file), input: p.input ?? "" }));
    }
    if (step.type === "exercise") {
      Object.assign(out, {
        starter: read(step.starter),
        spec: { static: step.static ?? [], runs: step.runs ?? [] },
        hints: (step.hints ?? []).map(text),
      });
    }
    return out;
  });
  return { id: meta.id, title: meta.title, summary: meta.summary, isa: meta.isa ?? "sic", microarch: meta.microarch ?? "functional", microarchOptions: meta.microarch_options ?? {}, panels: meta.panels ?? null, steps };
}

/** Datapath diagrams (content/datapaths/*.json), keyed by id. */
export function compileDatapaths(dir) {
  const out = {};
  if (!existsSync(dir)) return out;
  for (const name of readdirSync(dir).filter((n) => n.endsWith(".json")).sort()) {
    const datapath = JSON.parse(readFileSync(join(dir, name), "utf8"));
    const ids = new Set([...datapath.components, ...datapath.wires].map((item) => item.id));
    for (const binding of datapath.bindings) {
      for (const id of binding.highlight) {
        if (!ids.has(id)) throw new Error(`${name}: binding highlights unknown id ${id}`);
      }
    }
    out[datapath.id] = datapath;
  }
  return out;
}

export function compileLessons(root) {
  const { units } = parseToml(readFileSync(join(root, "units.toml"), "utf8"));
  return {
    datapaths: compileDatapaths(join(root, "..", "datapaths")),
    units: units.map((unit) => {
      const unitDir = join(root, unit.id);
      const lessons = readdirSync(unitDir)
        .filter((name) => existsSync(join(unitDir, name, "lesson.toml")))
        .map((name) => {
          const dir = join(unitDir, name);
          return { order: parseToml(readFileSync(join(dir, "lesson.toml"), "utf8")).order ?? 0, dir };
        })
        .sort((a, b) => a.order - b.order)
        .map(({ dir }) => compileLesson(dir));
      return { id: unit.id, title: unit.title, summary: unit.summary, lessons };
    }),
  };
}
