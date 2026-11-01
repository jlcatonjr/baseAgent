// e2e checks for round 3, plan P1 (UX-256): on One family, when the data came by link, each dot of "One value per run"
// is a real SVG link (<a href> holding its circle) to its run page, so it opens in a new page by Ctrl/Cmd-click or
// middle-click, opens by Enter with no key handler of the page's own, and carries the mark (name, tab stop, tooltip)
// on the anchor, never the circle. Data from disk keeps plain dots. mutations.d/r3_links.mjs proves the checks.
export function register({ check, MAN, ROOT, path }) {
  const text = async (page, sel) => ((await page.locator(sel).first().innerText().catch(() => "")) || "").replace(/\s+/g, " ").trim();
  const A = "r3-links-anchors", D = "r3-links-disk";
  const settle = async (page) => { await page.waitForLoadState("networkidle"); await page.waitForTimeout(600); };
  const isRun = async (page, id) => { const u = new URL(page.url());
    return u.pathname.endsWith("/run/index.html") && u.searchParams.get("run") === id && !!u.searchParams.get("manifest") &&
      (await text(page, "#run-h")).startsWith(`Run ${id}:`); };
  return {
    pages: {
      [A]: { url: `ensemble/index.html?manifest=${MAN}` },
      [D]: { url: `ensemble/index.html?manifest=${MAN}` },
      "r3-links-more": { url: `ensemble/index.html?manifest=${MAN}` },
    },
    tests: {
      // UX-264, 265, 267: the arrow keys move among the run links; the chart says Enter opens a run; the run ids in the
      // table are links to the same runs; a focused link rings its dot.
      async "r3-links-more"(page) {
        const M = "r3-links-more";
        const first = page.locator('#dist a.run[tabindex="0"]');
        await first.focus();
        const a = await page.evaluate(() => document.activeElement.getAttribute("href"));
        await page.keyboard.press("ArrowRight");
        const b = await page.evaluate(() => document.activeElement.matches("#dist a.run") ? document.activeElement.getAttribute("href") : null);
        check(M, "the arrow keys move from one run link to the next", a && b && a !== b, `${a} -> ${b}`);
        const ring = await page.evaluate(() => getComputedStyle(document.activeElement.querySelector("circle")).strokeWidth);
        check(M, "a focused run link rings its own dot", ring === "3px", ring);
        const desc = await page.evaluate(() => { const svg = document.querySelector("#dist a.run").ownerSVGElement; return document.getElementById(svg.getAttribute("aria-describedby"))?.textContent ?? ""; });
        check(M, "the chart says Enter opens a run", desc.includes("Enter opens the run"), desc);
        const dots = await page.$$eval("#dist a.run", (as) => as.map((x) => new URL(x.getAttribute("href"), location.href).href));
        const cells = await page.$$eval("#dist-twin tbody td:first-child a", (as) => as.map((x) => x.href));
        check(M, "the run ids in the table link to the same runs as the dots", cells.length > 0 && cells.every((h) => dots.includes(h)), `${cells.length} links`);
      },
      async [A](page) {
        const manifest = new URL(page.url()).searchParams.get("manifest");
        const links = page.locator("#dist a.run");
        const info = await links.evaluateAll((as) => as.map((a) => {
          const u = new URL(a.getAttribute("href"), location.href);   // as a copied link resolves it (SVG a.href is not a string)
          const c = a.querySelector("circle");
          return { run: u.searchParams.get("run"), path: u.pathname, manifest: u.searchParams.get("manifest"), label: a.getAttribute("aria-label") ?? "",
            role: a.getAttribute("role"), mark: a.hasAttribute("data-mark"), tab: a.getAttribute("tabindex"), circles: a.querySelectorAll("circle").length,
            bare: !!c && !["aria-label", "data-mark", "tabindex", "role"].some((x) => c.hasAttribute(x)) };
        }));
        check(A, "each dot is an <a> whose href is its run page, on the open data",
          info.length > 0 && info.every((d) => d.path.endsWith("/run/index.html") && d.manifest === manifest && d.run && d.label.startsWith(`${d.run},`)),
          JSON.stringify(info.slice(0, 2)));
        check(A, "the anchor carries the mark and the circle none of it",
          info.every((d) => d.role === "link" && d.mark && d.circles === 1 && d.bare) && info.filter((d) => d.tab === "0").length === 1 &&
          (await page.locator("#dist circle[data-mark], #dist circle[aria-label], #dist circle[tabindex]").count()) === 0, JSON.stringify(info.slice(0, 2)));
        check(A, "the caption says each dot opens its run", (await page.textContent("#dist-cap")).includes("Each dot opens its run."));
        // Ctrl/Cmd-click and middle-click open the run in a new page, and leave this one where it is.
        const before = page.url();
        const id1 = info[1].run;
        const [p1] = await Promise.all([page.context().waitForEvent("page", { timeout: 5000 }).catch(() => null),
          links.nth(1).click({ modifiers: ["ControlOrMeta"], force: true })]);
        if (p1) await settle(p1);
        check(A, "Ctrl/Cmd-click on a dot opens its run in a new page", !!p1 && (await isRun(p1, id1)) && page.url() === before, p1 ? p1.url() : "no new page");
        if (p1) await p1.close();
        const id2 = info[2].run;
        const [p2] = await Promise.all([page.context().waitForEvent("page", { timeout: 5000 }).catch(() => null),
          links.nth(2).click({ button: "middle", force: true })]);
        if (p2) await settle(p2);
        check(A, "a middle-click on a dot opens its run in a new page", !!p2 && (await isRun(p2, id2)) && page.url() === before, p2 ? p2.url() : "no new page");
        if (p2) await p2.close();
        // The tooltip shows on the anchor's focus, and Enter on it follows the link.
        const id3 = info[3 % info.length].run;
        await links.nth(3 % info.length).focus();
        await page.waitForTimeout(150);
        const active = await page.evaluate(() => `${document.activeElement?.tagName}.${document.activeElement?.getAttribute("class")}`);
        const tip = await text(page, "#tooltip");
        check(A, "the tooltip shows on the focused anchor", active === "a.run" && (await page.locator("#tooltip").isVisible()) && tip.includes(`${id3}, seed`) && tip.includes(`open run ${id3}`), `${active} | ${tip}`);
        await page.keyboard.press("Enter");
        await settle(page);
        check(A, "Enter on the focused anchor opens its run", await isRun(page, id3), page.url());
      },
      async [D](page) {
        await page.locator("summary", { hasText: "Open other data" }).click();
        await page.locator("input[type=file][webkitdirectory]").setInputFiles(path.join(ROOT, "fixtures/schelling-sweep"));
        await page.waitForTimeout(1200);
        const dots = await page.locator("#dist circle.run").count();
        const anchors = await page.locator("#dist a").count();
        check(D, "data from disk: plain dots, no anchors", dots > 0 && anchors === 0, `${dots} dots, ${anchors} anchors`);
        check(D, "data from disk: the caption offers no run to open", !(await page.textContent("#dist-cap")).includes("opens its run"));
      },
    },
  };
}
