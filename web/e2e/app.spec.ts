import { expect, test, type Page } from "@playwright/test";

async function ready(page: Page) {
  await page.addInitScript(() => {
    if (!localStorage.getItem("cpusim.mode")) localStorage.setItem("cpusim.mode", "sandbox");
  });
  await page.goto("/");
  await expect(page.getByTestId("banner")).toBeHidden({ timeout: 45_000 });
  // The COPY example is loaded and assembled on first visit.
  await expect(page.getByTestId("reg-PC")).toContainText("001000");
}

test("assemble, step, undo and run the COPY example", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await ready(page);

  await expect(page.getByTestId("object-code").or(page.getByTestId("assembler"))).toBeVisible();

  await page.getByTestId("step").click(); // STL RETADR
  await expect(page.getByTestId("reg-PC")).toContainText("001003");
  await page.getByTestId("step").click(); // JSUB RDREC
  await expect(page.getByTestId("reg-PC")).toContainText("002039");
  await expect(page.getByTestId("reg-L")).toContainText("001006");

  await page.getByTestId("undo").click();
  await expect(page.getByTestId("reg-PC")).toContainText("001003");

  await page.getByTestId("input").fill("HELLO\\0\\0");
  await page.getByTestId("reset").click();
  await page.getByTestId("run").click();
  // COPY returns to its caller: L points at the monitor's J * at the top of memory.
  await expect(page.getByTestId("status")).toContainText("程式已停止");
  await expect(page.getByTestId("output")).toHaveText("HELLOEOF");
  await expect(page.getByTestId("reg-PC")).toContainText("007FFD");
  expect(errors).toEqual([]);
});

test("assembly errors are reported with line numbers", async ({ page }) => {
  await ready(page);
  const editor = page.locator(".cm-content");
  await editor.click();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.type(" START 0\n LDA NOWHERE\n END\n");
  await page.getByTestId("assemble").click();
  await expect(page.getByTestId("asm-errors")).toContainText("L2: Undefined symbol: NOWHERE");
});

test("breakpoints stop a run", async ({ page }) => {
  await ready(page);
  // Line 28 of copy.asm is "RLOOP TD INPUT" at address 203F.
  const gutter = page.locator(".cm-breakpoints .cm-gutterElement").nth(28);
  await gutter.click();
  await page.getByTestId("run").click();
  await expect(page.getByTestId("status")).toContainText(/中斷點|breakpoint/);
  await expect(page.getByTestId("reg-PC")).toContainText("00203F");
});

test("language switch", async ({ page }) => {
  await ready(page);
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByTestId("status")).toContainText("Ready");
  await expect(page.getByTestId("step")).toContainText("Step");
});

test("works offline after the first visit", async ({ page, context }) => {
  await ready(page);
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
  });
  await page.reload(); // now controlled by the service worker, which caches everything
  await expect(page.getByTestId("banner")).toBeHidden({ timeout: 45_000 });
  await context.setOffline(true);
  await page.reload();
  await expect(page.getByTestId("banner")).toBeHidden({ timeout: 45_000 });
  await page.getByTestId("step").click();
  await expect(page.getByTestId("reg-PC")).toContainText("001003");
});
