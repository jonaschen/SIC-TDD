import { describe, expect, it } from "vitest";
// @ts-expect-error -- plain ESM build script without type declarations
import { compileLessons, parseSections } from "../../scripts/lessons.mjs";

const root = decodeURIComponent(new URL("../../../content/lessons", import.meta.url).pathname);

describe("lesson bundle", () => {
  it("splits markdown into rendered sections", () => {
    const sections = parseSections("## Hello {#a}\n\nSome **bold**.\n\n## {#b}\n\nPlain");
    expect(sections.a).toContain("<h3>Hello</h3>");
    expect(sections.a).toContain("<strong>bold</strong>");
    expect(sections.b).toBe("<p>Plain</p>\n");
  });

  it("compiles the course without leaking solutions", () => {
    const bundle = compileLessons(root);
    expect(bundle.units.map((u: { id: string }) => u.id)).toEqual(["u1", "u2", "u3", "u4", "u5", "u6", "u7", "u8"]);
    expect(Object.keys(bundle.datapaths)).toContain("sic-functional");
    expect(Object.keys(bundle.datapaths)).toContain("sicxe-functional");
    expect(Object.keys(bundle.datapaths)).toContain("rv32i-functional");
    const lessons = bundle.units.flatMap((u: { lessons: unknown[] }) => u.lessons);
    expect(lessons.length).toBeGreaterThanOrEqual(10);
    const json = JSON.stringify(bundle);
    expect(json).not.toContain("solution");
    for (const lesson of lessons as { steps: { type: string; text: Record<string, string> }[] }[]) {
      for (const step of lesson.steps) expect(step.text["zh-TW"]).toBeTruthy();
    }
  });
});
