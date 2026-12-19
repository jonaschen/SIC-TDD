import { expect, test, type Page } from "@playwright/test";

async function sandbox(page: Page, source?: string) {
  await page.addInitScript((src) => {
    localStorage.setItem("cpusim.mode", "sandbox");
    if (src) localStorage.setItem("cpusim.source", src);
  }, source);
  await page.goto("/");
  await expect(page.getByTestId("banner")).toBeHidden({ timeout: 45_000 });
}

const RELOC = "RELOC START 0\nFIRST LDA FIVE\n STA RES\n J *\nFIVE WORD 5\nRES RESW 1\n END FIRST\n";

test("the datapath lights up the paths of the last instruction", async ({ page }) => {
  await sandbox(page);
  await page.getByTestId("switch-datapath").click();
  await expect(page.getByTestId("datapath")).toBeVisible();
  await expect(page.locator('[data-wire="pc_mem"]')).not.toHaveClass(/lit/);
  await page.getByTestId("step").click(); // STL RETADR: no jump
  await expect(page.locator('[data-wire="pc_mem"]')).toHaveClass(/lit/);
  await expect(page.locator('[data-wire="inc_pc"]')).toHaveClass(/lit/);
  await page.getByTestId("step").click(); // JSUB RDREC: jump and link
  await expect(page.locator('[data-wire="ta_pc"]')).toHaveClass(/lit/);
  await expect(page.locator('[data-wire="pc_l"]')).toHaveClass(/lit/);
  await expect(page.locator('[data-wire="inc_pc"]')).not.toHaveClass(/lit/);
});

test("the assembler replay shows LOCCTR, SYMTAB and T records", async ({ page }) => {
  await sandbox(page);
  await page.getByTestId("switch-process").click();
  await expect(page.getByTestId("process-banner")).toContainText("Pass 1");
  await page.getByTestId("process-next").click(); // FIRST STL RETADR (comments are not listed)
  await expect(page.getByTestId("locctr")).toContainText("1000 → 1003");
  await expect(page.getByTestId("process-symtab")).toContainText("FIRST");
  await page.getByTestId("process-pass2").click(); // COPY START
  await page.getByTestId("process-next").click(); // FIRST STL RETADR
  await expect(page.getByTestId("process-banner")).toContainText("Pass 2");
  await expect(page.getByTestId("process-records")).toContainText("HCOPY  00100000107A");
  await expect(page.getByTestId("process-records")).toContainText("T00100003141033");
});

test("the loader relocates a program and it still runs", async ({ page }) => {
  await sandbox(page, RELOC);
  await page.getByTestId("switch-loader").click();
  await page.getByTestId("load-address").fill("3000");
  await page.getByRole("button", { name: "載入", exact: true }).click();
  await expect(page.getByTestId("reg-PC")).toContainText("003000");
  await page.getByTestId("loader-next").click();
  await page.getByTestId("loader-next").click(); // first M record
  await expect(page.getByTestId("loader-explain")).toContainText("0009 → 3009"); // LDA FIVE, FIVE at 0009
  await page.getByTestId("run").click();
  await expect(page.getByTestId("status")).toContainText("程式已停止");
  await expect(page.getByTestId("reg-PC")).toContainText("003006"); // the relocated J *
});

test("SIC/XE: switch ISA, run Beck's XE COPY and see the effective address", async ({ page }) => {
  await sandbox(page);
  await page.getByTestId("isa").selectOption("sicxe");
  await expect(page.locator(".cm-content")).toContainText("+JSUB");
  await expect(page.getByTestId("reg-B")).toBeVisible();
  await page.getByTestId("switch-ea").click();
  await page.getByTestId("step").click(); // STL RETADR -> next is LDB #LENGTH
  await expect(page.getByTestId("ea-formula")).toContainText("PC");
  await expect(page.getByTestId("ea-ta")).toContainText("00033");
  await page.getByTestId("input").fill("XE\\0\\0");
  await page.getByTestId("reset").click();
  await page.getByTestId("run").click();
  await expect(page.getByTestId("output")).toHaveText("XEEOF");
  await page.reload(); // the ISA choice is remembered
  await expect(page.getByTestId("banner")).toBeHidden({ timeout: 45_000 });
  await expect(page.getByTestId("isa")).toHaveValue("sicxe");
});

test("RISC-V: run the sum example and see a load's address", async ({ page }) => {
  await sandbox(page);
  await page.getByTestId("isa").selectOption("rv32i");
  await page.getByTestId("examples").selectOption("sum");
  await expect(page.locator(".cm-content")).toContainText("blt");
  await page.getByTestId("switch-ea").click();
  await page.getByTestId("step").click();
  await page.getByTestId("step").click(); // la = auipc + addi -> next is lw t1, 0(t0)
  await expect(page.getByTestId("ea-ta")).toContainText("2000");
  await page.getByTestId("run").click();
  await expect(page.getByTestId("output")).toHaveText("55");
  await expect(page.getByTestId("reg-a0")).toContainText("00000037");
});

test("5-stage pipeline: timing diagram, stalls without forwarding, predictor table", async ({ page }) => {
  await sandbox(page);
  await page.getByTestId("isa").selectOption("rv32i");
  await page.getByTestId("examples").selectOption("sum");
  await page.getByTestId("microarch").selectOption("pipe5");
  await page.getByTestId("switch-pipeline").click();
  await expect(page.getByTestId("pipeline")).toContainText("單步執行");
  for (let i = 0; i < 4; i++) await page.getByTestId("step").click();
  await expect(page.getByTestId("pipe-row")).toHaveCount(4);
  await expect(page.getByTestId("pipe-grid")).toContainText("WB");
  await page.getByTestId("predictor").selectOption("2bit");
  await page.getByTestId("run").click();
  await expect(page.getByTestId("output")).toHaveText("55");
  await expect(page.getByTestId("predictor-table")).toBeVisible();
  await expect(page.getByTestId("pipe-flushed").first()).toBeVisible();
  const withForwarding = await page.getByTestId("cpi").textContent();
  await page.getByTestId("forwarding").click();
  await expect(page.getByTestId("forwarding")).not.toBeChecked();
  await page.getByTestId("run").click();
  await expect(page.getByTestId("output")).toHaveText("55");
  await expect(page.getByTestId("pipeline")).toContainText("RAW");
  expect(Number(await page.getByTestId("cpi").textContent())).toBeGreaterThan(Number(withForwarding));
  await page.getByTestId("microarch").selectOption("functional"); // leave the sandbox as it was
});

test("data cache: configure in the sandbox, see the address split and the misses", async ({ page }) => {
  await sandbox(page);
  await page.getByTestId("isa").selectOption("rv32i");
  await page.getByTestId("examples").selectOption("sum");
  await page.getByTestId("switch-cache").click();
  await page.getByTestId("cache-enable").click();
  await expect(page.getByTestId("cache-enable")).toBeChecked();
  await expect(page.getByTestId("cache-size")).toBeVisible();
  for (let i = 0; i < 3; i++) await page.getByTestId("step").click(); // la (2) + lw
  await expect(page.getByTestId("addr-split")).toBeVisible();
  await expect(page.getByTestId("cache-outcome")).toContainText("強制性");
  await page.getByTestId("run").click();
  await expect(page.getByTestId("output")).toHaveText("55");
  const misses = Number(await page.getByTestId("cache-misses").textContent());
  await page.getByTestId("cache-block").selectOption("4");
  await page.getByTestId("run").click();
  await expect(page.getByTestId("output")).toHaveText("55");
  await expect(page.getByTestId("cache-misses")).not.toHaveText(String(misses));
  expect(Number(await page.getByTestId("cache-misses").textContent())).toBeGreaterThan(misses);
  await page.getByTestId("cache-enable").click(); // leave the sandbox as it was
  await expect(page.getByTestId("cache")).toContainText("勾選");
});
