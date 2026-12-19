// Runs the Python simulator core in Pyodide, off the main thread.
//
// Protocol (main -> worker):
//   { type: "init", baseUrl }                     -> { type: "ready", hello } | { type: "fatal", message }
//   { type: "call", id, method, params }          -> { type: "result", id, response }
// `response` is the parsed JSON response of cpusim.api.Api.handle().

interface PyodideLike {
  unpackArchive(buffer: ArrayBuffer, format: string, options?: { extractDir?: string }): void;
  runPython(code: string): unknown;
  globals: { get(name: string): unknown };
}

type Handle = (request: string) => string;

const scope = self as unknown as {
  postMessage(message: unknown): void;
  onmessage: ((event: MessageEvent) => void) | null;
};

let handle: Handle | null = null;

async function init(baseUrl: string): Promise<void> {
  const pyodideUrl = new URL("pyodide/", baseUrl).href;
  const { loadPyodide } = (await import(/* @vite-ignore */ `${pyodideUrl}pyodide.mjs`)) as {
    loadPyodide(options: { indexURL: string }): Promise<PyodideLike>;
  };
  const [pyodide, core] = await Promise.all([
    loadPyodide({ indexURL: pyodideUrl }),
    fetch(new URL("cpusim.zip", baseUrl)).then((r) => {
      if (!r.ok) throw new Error(`cpusim.zip: HTTP ${r.status}`);
      return r.arrayBuffer();
    }),
  ]);
  pyodide.unpackArchive(core, "zip", { extractDir: "/lib/cpusim_pkg" });
  pyodide.runPython(`
import sys
sys.path.insert(0, "/lib/cpusim_pkg")
from cpusim.api import Api
_api = Api()
_handle = _api.handle
`);
  handle = pyodide.globals.get("_handle") as Handle;
}

function call(method: string, params: unknown): unknown {
  if (!handle) throw new Error("Simulator not initialised");
  return JSON.parse(handle(JSON.stringify({ id: 0, method, params })));
}

scope.onmessage = async (event: MessageEvent) => {
  const message = event.data;
  if (message.type === "init") {
    try {
      await init(message.baseUrl);
      scope.postMessage({ type: "ready", hello: call("hello", {}) });
    } catch (error) {
      scope.postMessage({ type: "fatal", message: String(error) });
    }
  } else if (message.type === "call") {
    let response: unknown;
    try {
      response = call(message.method, message.params);
    } catch (error) {
      response = { ok: false, error: { type: "WorkerError", message: String(error) } };
    }
    scope.postMessage({ type: "result", id: message.id, response });
  }
};
