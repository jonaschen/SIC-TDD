import { expect, test, type Page } from "@playwright/test";

async function home(page: Page) {
  await page.goto("/");
  await expect(page.getByTestId("course-home")).toBeVisible();
  await expect(page.getByTestId("banner")).toBeHidden({ timeout: 45_000 });
}

test("course home lists the units and continues with the first lesson", async ({ page }) => {
  await home(page);
  await expect(page.getByTestId("lesson-u1-01-memory")).toBeVisible();
  await expect(page.getByTestId("lesson-u2-07-io")).toBeVisible();
  await page.getByTestId("continue").click();
  await expect(page.getByTestId("lesson-pane")).toContainText("記憶體");
  await expect(page.getByTestId("step-read")).toBeVisible();
});

test("predict and quiz steps in lesson U1-02", async ({ page }) => {
  await home(page);
  await page.getByTestId("lesson-u1-02-cycle").click();
  await page.getByTestId("next").click(); // read -> watch
  await expect(page.getByTestId("step-watch")).toBeVisible();
  await expect(page.getByTestId("reg-PC")).toContainText("002000");
  await page.getByTestId("step").click();
  await expect(page.getByTestId("note")).toContainText("ADD");

  await page.getByTestId("next").click(); // -> datapath reading
  await expect(page.getByTestId("datapath")).toBeVisible();
  await page.getByTestId("next").click(); // -> predict PC
  await expect(page.getByTestId("step-predict")).toBeVisible();
  await expect(page.getByTestId("reg-PC")).toContainText("002003"); // ran to the ADD line
  await page.getByTestId("predict-input").fill("2006");
  await page.getByTestId("predict-submit").click();
  await expect(page.getByTestId("predict-verdict")).toContainText("答對了");
  await expect(page.getByTestId("reg-PC")).toContainText("002006");

  await page.getByTestId("next").click(); // -> predict A, answered wrongly
  await page.getByTestId("predict-input").fill("7");
  await page.getByTestId("predict-submit").click();
  await expect(page.getByTestId("predict-verdict")).toContainText("正確答案是 3");

  await page.getByTestId("next").click(); // -> quiz
  await page.getByTestId("choice-0").click();
  await expect(page.getByTestId("choice-0")).toHaveClass(/wrong/);
  await page.getByTestId("choice-1").click();
  await expect(page.getByTestId("quiz-feedback")).toContainText("答對了");

  await page.getByTestId("next").click(); // finish -> back home, lesson complete
  await expect(page.getByTestId("lesson-u1-02-cycle")).toContainText("✓");
});

test("exercise check reports failures and then passes", async ({ page }) => {
  await home(page);
  await page.getByTestId("lesson-u1-03-first-program").click();
  await page.getByTestId("next").click(); // -> exercise
  await expect(page.locator(".cm-content")).toContainText("ALPHA");

  await page.getByTestId("check").click(); // the starter does not add anything yet
  await expect(page.getByTestId("check-report")).toContainText("這題需要用到 ADD 指令");

  // Insert the missing instructions after line 2 (FIRST LDA ALPHA).
  await page.locator(".cm-line").nth(2).click();
  await page.keyboard.press("Home");
  await page.keyboard.type("         ADD     BETA\n         ADD     GAMMA\n         STA     TOTAL\n");
  await page.getByTestId("check").click();
  await expect(page.getByTestId("check-report")).toContainText("全部通過");

  // Code and progress survive a reload; the sandbox program is untouched.
  await page.reload();
  await page.getByTestId("lesson-u1-03-first-program").click(); // complete: opens at step 1
  await expect(page.getByTestId("step-read")).toBeVisible();
  await expect(page.locator(".cm-content")).toContainText("ADD     GAMMA"); // previews the saved code
  await page.locator(".dot").nth(1).click();
  await expect(page.getByTestId("step-exercise")).toBeVisible();
  await expect(page.locator(".cm-content")).toContainText("ADD     GAMMA");
  await page.getByTestId("mode-sandbox").click();
  await expect(page.locator(".cm-content")).toContainText("COPY");
});

test("U3 asks for object code without running the program", async ({ page }) => {
  await home(page);
  await page.getByTestId("lesson-u3-02-pass2").click();
  await page.getByTestId("next").click(); // -> predict object code of LDA ALPHA
  await expect(page.getByTestId("process")).toBeVisible();
  await page.getByTestId("predict-input").fill("00 10 0c");
  await page.getByTestId("predict-submit").click();
  await expect(page.getByTestId("predict-verdict")).toContainText("答對了");
});

test("U5 compares SIC, SIC/XE and RISC-V side by side and predicts a RISC-V register", async ({ page }) => {
  await home(page);
  await page.getByTestId("lesson-u5-03-cisc-risc").click();
  await page.getByTestId("next").click(); // -> compare
  await expect(page.getByTestId("compare")).toBeVisible({ timeout: 20_000 });
  const reads = page.getByTestId("compare-data_reads");
  await expect(reads).toContainText("31");
  await expect(reads).toContainText("5");
  await home(page);
  await page.getByTestId("lesson-u5-01-loadstore").click();
  await page.getByTestId("next").click(); // watch
  await page.getByTestId("next").click(); // predict a2 after add
  await expect(page.getByTestId("reg-a2")).toBeVisible();
  await page.getByTestId("predict-input").fill("12");
  await page.getByTestId("predict-submit").click();
  await expect(page.getByTestId("predict-verdict")).toContainText("答對了");
});

test("U6 switches forwarding per step and grades the reordering exercise by cycles", async ({ page }) => {
  await home(page);
  await page.getByTestId("lesson-u6-02-forwarding").click();
  await page.getByTestId("next").click(); // watch without forwarding
  await expect(page.getByTestId("pipeline")).toContainText("✗");
  await page.getByTestId("next").click(); // predict stall cycles
  await page.getByTestId("predict-input").fill("6");
  await page.getByTestId("predict-submit").click();
  await expect(page.getByTestId("predict-verdict")).toContainText("答對了");
  await page.getByTestId("next").click(); // watch with forwarding
  await expect(page.getByTestId("pipeline")).toContainText("✓");
  await home(page);
  await page.getByTestId("lesson-u6-03-load-use").click();
  for (let i = 0; i < 4; i++) await page.getByTestId("next").click(); // -> exercise (quiz may need answering)
  await expect(page.getByTestId("step-exercise")).toBeVisible();
  await page.getByTestId("check").click();
  await expect(page.getByTestId("check-report")).toContainText("15");
});

test("U8 predicts cache misses and grades the padding exercise", async ({ page }) => {
  await home(page);
  await page.getByTestId("lesson-u8-02-conflicts").click();
  await page.getByTestId("next").click(); // watch
  await expect(page.getByTestId("cache")).toContainText("直接映射");
  await page.getByTestId("next").click(); // predict misses
  await page.getByTestId("predict-input").fill("16");
  await page.getByTestId("predict-submit").click();
  await expect(page.getByTestId("predict-verdict")).toContainText("答對了");
  await expect(page.getByTestId("cache-misses")).toHaveText("16");
  await page.getByTestId("next").click(); // quiz
  await page.getByTestId("next").click(); // predict with 2 ways
  await expect(page.getByTestId("cache")).toContainText("2 路");
  await page.getByTestId("next").click(); // exercise
  await page.getByTestId("check").click();
  await expect(page.getByTestId("check-report")).toContainText("16");
});
