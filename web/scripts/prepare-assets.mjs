// Copies the Pyodide runtime and packs the Python core (core/src/cpusim) into
// public/ so the app is fully self-hosted and works offline.
import { cpSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { zipSync } from "fflate";
import { compileLessons } from "./lessons.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const web = join(here, "..");
const publicDir = join(web, "public");
const coreSrc = join(web, "..", "core", "src");

// 1. Pyodide runtime
const pyodideSrc = join(web, "node_modules", "pyodide");
const pyodideDst = join(publicDir, "pyodide");
mkdirSync(pyodideDst, { recursive: true });
const runtime = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"];
for (const file of runtime) cpSync(join(pyodideSrc, file), join(pyodideDst, file));

// 2. Python core as a zip (deterministic: sorted entries, fixed timestamps)
const files = {};
function walk(dir) {
  for (const name of readdirSync(dir).sort()) {
    const path = join(dir, name);
    if (name === "__pycache__" || name.endsWith(".egg-info")) continue;
    if (statSync(path).isDirectory()) walk(path);
    else if (name.endsWith(".py") || name.endsWith(".asm")) {
      files[relative(coreSrc, path).split("\\").join("/")] = [
        readFileSync(path),
        { mtime: new Date("2020-01-01T00:00:00Z") },
      ];
    }
  }
}
walk(join(coreSrc, "cpusim"));
writeFileSync(join(publicDir, "cpusim.zip"), zipSync(files, { level: 9 }));
// 3. Service worker (offline support). The Pyodide runtime is immutable per
//    version, so it is cached first; everything else is network-first.
const pyodideVersion = JSON.parse(readFileSync(join(pyodideSrc, "package.json"), "utf8")).version;
writeFileSync(join(publicDir, "sw.js"), readFileSync(join(here, "sw.template.js"), "utf8")
  .replaceAll("__PYODIDE_VERSION__", pyodideVersion));

// 4. Lessons bundle
const lessons = compileLessons(join(web, "..", "content", "lessons"));
writeFileSync(join(publicDir, "lessons.json"), JSON.stringify(lessons));
const lessonCount = lessons.units.reduce((n, u) => n + u.lessons.length, 0);

console.log(`prepare-assets: ${lessonCount} lessons, ${Object.keys(files).length} core files, Pyodide ${runtime.length} files`);
