// e2e checks for round 2, lane L5 (UX-232, R18's second half): on One family, each dot of "One value per run" opens
// its run, by click or Enter, when the data came by link; data from disk gives no link. mutations.d/r2_l5.mjs proves it.
// Since round 3 (P1, UX-256) each such dot is an SVG <a href> holding its circle: the checks select '#dist a.run'.
export function register({ check, MAN, ROOT, path }) {
  const text = async (page, sel) => ((await page.locator(sel).first().innerText().catch(() => "")) || "").replace(/\s+/g, " ").trim();
  const N = "r2-l5-run-links";
  // the run a link opens, from its href; and the run its name gives (the name starts with the run's id)
  const runOf = (href) => (href ? new URL(href, "http://x/ensemble/").searchParams.get("run") : null);
  return {
    pages: {
      [N]: { url: `ensemble/index.html?manifest=${MAN}` },
    },
    tests: {
      async [N](page) {
        const dots = page.locator("#dist a.run");
        const n = await dots.count();
        const roles = await dots.evaluateAll((ds) => ds.map((d) => [d.getAttribute("role"), d.getAttribute("aria-label"), d.getAttribute("href")]));
        check(N, "every dot is a link that names the run it opens", n > 0 && roles.every(([r, l, h]) => r === "link" && runOf(h) && (l ?? "").startsWith(`${runOf(h)},`)), JSON.stringify(roles.slice(0, 3)));
        const dot = dots.nth(1);
        const id = runOf(await dot.getAttribute("href"));
        await dot.focus();
        await page.waitForTimeout(150);
        check(N, "a dot's tooltip says it opens its run", (await text(page, "#tooltip")).includes(`open run ${id}`), await text(page, "#tooltip"));
        await page.keyboard.press("Enter");
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(600);
        check(N, "Enter on a dot opens its run", /\/run\/index\.html\?/.test(page.url()) && new URL(page.url()).searchParams.get("run") === id &&
          (await text(page, "#run-h")).startsWith(`Run ${id}:`), `${page.url()} | ${await text(page, "#run-h")}`);
        await page.goBack();
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(600);
        const other = page.locator("#dist a.run").nth(2);
        const id2 = runOf(await other.getAttribute("href"));
        await other.click({ force: true });
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(600);
        check(N, "a click on a dot opens its run", new URL(page.url()).searchParams.get("run") === id2 && (await text(page, "#run-h")).startsWith(`Run ${id2}:`), page.url());
        // Data from disk has no address to open a run at: no link, and the tooltip says only what the dot is.
        await page.goBack();
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(600);
        await page.locator("summary", { hasText: "Open other data" }).click();
        await page.locator("input[type=file][webkitdirectory]").setInputFiles(path.join(ROOT, "fixtures/schelling-sweep"));
        await page.waitForTimeout(1200);
        const disk = await page.locator("#dist circle.run").evaluateAll((ds) => ds.map((d) => [d.getAttribute("role"), d.getAttribute("aria-label"), d.closest("a") ? "in a link" : ""]));
        await page.locator("#dist [data-mark]").first().focus();   // the dot's mark, a link or not, so a dead link is still caught
        await page.waitForTimeout(150);
        const tip = await text(page, "#tooltip");
        check(N, "data from disk: the dots are no links, and their tooltip offers none",
          disk.length > 0 && disk.every(([r, l, a]) => r !== "link" && !l.includes("open run") && !a) && (await page.locator("#dist a").count()) === 0 &&
          tip !== "" && !tip.includes("open run"), `${JSON.stringify(disk.slice(0, 2))} | ${tip}`);
      },
    },
  };
}
