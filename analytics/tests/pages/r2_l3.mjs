// Round 2, lane L3 (Results and Versions): checks for UX-241 and UX-243 (UX-248's callers are checked by
// paths_fixes.mjs's missing-folder check). Mutations in mutations.d/r2_l3.mjs.
export function register({ check }) {
  const text = async (page, sel) => ((await page.locator(sel).first().innerText().catch(() => "")) || "").replace(/\s+/g, " ").trim();
  return {
    pages: {
      "r2-l3-summary-name": { url: "results/index.html", results: true },
      "r2-l3-versions-unknown": { url: "versions/index.html?root=no-such-folder", results: true },
    },
    tests: {
      // UX-241: where focus lands on opening an experiment, its name is heard, not just "Summary".
      async "r2-l3-summary-name"(page) {
        await page.selectOption("#root", { label: "examples" });
        await page.waitForTimeout(500);
        await page.getByRole("link", { name: "Threshold sweep", exact: true }).click();
        await page.waitForTimeout(800);
        const name = await page.evaluate(() => document.activeElement?.textContent.replace(/\s+/g, " ").trim());
        check("r2-l3-summary-name", "the focused heading names the open experiment", name === "Threshold sweep: Summary", name);
      },
      // UX-243: Versions says when the address names a folder that isn't registered.
      async "r2-l3-versions-unknown"(page) {
        const n = await text(page, "#substituted");
        check("r2-l3-versions-unknown", "Versions names an unknown folder in the address", n.includes("no-such-folder") && n.includes("showing"), n);
      },
    },
  };
}
