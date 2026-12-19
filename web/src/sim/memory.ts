// A local copy of simulated memory, kept in sync from API views.
import type { View } from "./types";

export function decodeBase64(data: string): Uint8Array {
  const binary = atob(data);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

/** Returns a new image with the view's memory changes applied (or the same image if none). */
export function applyMemory(image: Uint8Array, view: Pick<View, "memory_full" | "memory_blocks">): Uint8Array {
  if (view.memory_full !== undefined) return decodeBase64(view.memory_full);
  if (view.memory_blocks.length === 0) return image;
  const next = image.slice();
  for (const block of view.memory_blocks) next.set(decodeBase64(block.data), block.addr);
  return next;
}

/** Addresses written by the events of the last step(s), for highlighting. */
export function writtenAddresses(view: Pick<View, "events">): Set<number> {
  const written = new Set<number>();
  for (const event of view.events) {
    if (event.kind !== "mem_write") continue;
    const length = (event.new as string).length / 2;
    for (let i = 0; i < length; i++) written.add((event.addr as number) + i);
  }
  return written;
}

/** Registers changed by the events of the last step(s). */
export function changedRegisters(view: Pick<View, "events">): Set<string> {
  return new Set(view.events.filter((e) => e.kind === "reg_write").map((e) => e.reg as string));
}
