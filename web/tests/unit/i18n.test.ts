import { describe, expect, it } from "vitest";
import { translate } from "../../src/i18n";

describe("translate", () => {
  it("uses the requested language and interpolates parameters", () => {
    expect(translate("zh-TW", "toolbar.step")).toBe("單步");
    expect(translate("en", "toolbar.step")).toBe("Step");
    expect(translate("en", "console.remaining", { n: 3 })).toBe("3 bytes left");
  });
});
