// Promise-based client for the simulator worker.
import type { CheckReport, CheckSpec } from "../lessons/types";
import type { AssemblyResult, Hello, LoadResult, View, Measurement, MicroarchOptions } from "./types";

type ApiResponse = { ok: true; result: unknown } | { ok: false; error: { type: string; message: string } };

export class SimError extends Error {
  constructor(public type: string, message: string) {
    super(message);
  }
}

export class SimClient {
  private worker: Worker;
  private nextId = 1;
  private pending = new Map<number, (response: ApiResponse) => void>();
  readonly ready: Promise<Hello>;

  constructor() {
    this.worker = new Worker(new URL("../worker/sim.worker.ts", import.meta.url), { type: "module" });
    this.ready = new Promise((resolve, reject) => {
      this.worker.onmessage = (event: MessageEvent) => {
        const message = event.data;
        if (message.type === "ready") resolve(message.hello.result as Hello);
        else if (message.type === "fatal") reject(new Error(message.message));
        else if (message.type === "result") {
          this.pending.get(message.id)?.(message.response);
          this.pending.delete(message.id);
        }
      };
      this.worker.onerror = (event) => reject(new Error(event.message || "Worker failed to start"));
    });
    const baseUrl = new URL(import.meta.env.BASE_URL, window.location.href).href;
    this.worker.postMessage({ type: "init", baseUrl });
  }

  call<T>(method: string, params: Record<string, unknown> = {}): Promise<T> {
    const id = this.nextId++;
    return new Promise<T>((resolve, reject) => {
      this.pending.set(id, (response) => {
        if (response.ok) resolve(response.result as T);
        else reject(new SimError(response.error.type, response.error.message));
      });
      this.worker.postMessage({ type: "call", id, method, params });
    });
  }

  assemble = (source: string, loadAddress: number | null = null) =>
    this.call<{ assembly: AssemblyResult; load: LoadResult | null; view: View }>("assemble", {
      source,
      load_address: loadAddress,
    });
  load = (loadAddress: number | null) => this.call<{ load: LoadResult; view: View }>("load", { load_address: loadAddress });
  reset = () => this.call<View>("reset");
  step = (n = 1) => this.call<View>("step", { n });
  run = (maxSteps: number, fast: boolean) => this.call<View>("run", { max_steps: maxSteps, fast });
  undo = (n = 1) => this.call<View>("undo", { n });
  setBreakpoints = (addresses: number[]) => this.call<number[]>("set_breakpoints", { addresses });
  setInput = (text: string) => this.call<View>("set_input", { text });
  examples = () => this.call<string[]>("examples");
  setIsa = (isa: string) => this.call<{ hello: Hello; view: View }>("set_isa", { isa });
  setMicroarch = (microarch: string, options: MicroarchOptions) =>
    this.call<{ hello: Hello; load: LoadResult | null; view: View }>("set_microarch", { microarch, options });
  example = (name: string) => this.call<string>("example", { name });
  compare = (programs: { isa: string; source: string; input?: string }[]) =>
    this.call<Measurement[]>("compare", { programs });
  check = (source: string, spec: CheckSpec) => this.call<CheckReport>("check", { source, spec });
}
