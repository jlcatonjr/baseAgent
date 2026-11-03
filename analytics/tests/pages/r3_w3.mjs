// Round 2's W3 fixes after the UX audit (UX-253, 255, 261, 262, 263): checks here, mutations in mutations.d/r3_w3.mjs.
export function register({ check, MAN, ROOT, path }) {
  const text = async (page, sel) => ((await page.locator(sel).first().innerText().catch(() => "")) || "").replace(/\s+/g, " ").trim();
  return {
    pages: {
      "r3-notice-stays": { url: `replay/index.html?manifest=${MAN}&run=r13` },
      "r3-alert-recovers": { url: `ensemble/index.html?manifest=${MAN}` },
      "r3-replay-title": { url: `replay/index.html?manifest=${MAN}&config=7d2196a0d122b488&run=r09` },
      "r3-market-legend": { url: "run/index.html?manifest=../fixtures/cda-market/manifest.json&run=r1" },
    },
    tests: {
      // UX-253: a notice stays while what it says is still true (a speed change), and goes when the family changes.
      async "r3-notice-stays"(page) {
        await page.waitForTimeout(200);
        const before = await text(page, "#substituted");
        await page.selectOption("#config", { index: 0 });
        await page.waitForTimeout(500);
        const playable = await page.locator("#speed").isVisible();
        if (playable) await page.selectOption("#speed", { index: 0 });
        check("r3-notice-stays", "a notice goes when the family it names changes", before.includes("r13") && (await page.locator("#substituted").count()) === 0, before);
        await page.goto(page.url().replace(/replay\/index\.html\?.*$/, `replay/index.html?manifest=${encodeURIComponent(MAN)}&config=26424a9dceadbcb0&run=r99`));
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(400);
        await page.selectOption("#speed", { index: 0 });
        await page.waitForTimeout(200);
        check("r3-notice-stays", "a speed change leaves the notice", (await text(page, "#substituted")).includes("r99"), await text(page, "#substituted"));
      },
      // UX-255: after an error, the reader's next good choice clears the alert.
      async "r3-alert-recovers"(page) {
        await page.locator("summary", { hasText: "Open other data" }).click();
        await page.locator("input[type=file][webkitdirectory]").setInputFiles(path.join(ROOT, "fixtures/results-root/experiments/20261030-000000-interrupted"));
        await page.waitForTimeout(500);
        const had = await page.getByRole("alert").count();
        await page.selectOption("#reporter", { index: 1 });
        await page.waitForTimeout(400);
        check("r3-alert-recovers", "a good choice after an error clears the alert", had === 1 && (await page.getByRole("alert").count()) === 0 && (await page.locator("#status").isVisible()));
      },
      // UX-263: the run's replay is titled by its run, not a file.
      async "r3-replay-title"(page) {
        const title = await page.title();
        check("r3-replay-title", "the run's replay is titled by its run", title.startsWith("run r09 ·") && !/\.json|\.\.\//.test(title), title);
      },
      // UX-261, UX-262: the CE price is said in words with a dashed swatch; the hub's serve command is code.
      async "r3-market-legend"(page) {
        const ce = await page.locator('[data-legend="market"] span', { hasText: "CE price" }).first();
        check("r3-market-legend", "the CE price legend says it in words, with a dashed swatch",
          (await ce.innerText()).includes("CE price (dashed line)") && (await ce.locator("line[stroke-dasharray]").count()) === 1);
      },
    },
  };
}
