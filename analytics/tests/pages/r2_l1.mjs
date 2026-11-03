// e2e checks for round 2's lane L1 (shared UI: lib/ui.js, lib/context.js, lib/hub.js): UX-238, 239, 244, 248, 249.
// Each check reads what the reader meets; mutations.d/r2_l1.mjs proves each one catches its defect.
export function register({ check, MAN, ROOT, path, fs, registry }) {
  const text = async (page, sel) => ((await page.locator(sel).first().innerText().catch(() => "")) || "").replace(/\s+/g, " ").trim();
  const openFolder = async (page, dir) => {
    await page.locator("summary", { hasText: "Open other data" }).click().catch(() => {});
    await page.locator("input[type=file][webkitdirectory]").setInputFiles(path.join(ROOT, dir));
    await page.waitForTimeout(800);
  };
  return {
    pages: {
      "r2-l1-alert": { url: `ensemble/index.html?manifest=${MAN}` },
      "r2-l1-keys": { url: `ensemble/index.html?manifest=${MAN}` },
      "r2-l1-substituted": { url: `ensemble/index.html?manifest=${MAN}&config=nope` },
      "r2-l1-hub-missing": { url: "results/index.html", results: true },
      "r2-l1-folder-unnamed": { url: "results/index.html", results: true },
    },
    tests: {
      // UX-238: an error is its own alert, the status line stays a status, and the next good status clears the alert.
      async "r2-l1-alert"(page) {
        await openFolder(page, "fixtures/results-root/experiments/20261030-000000-interrupted");
        const alert = page.getByRole("alert");
        check("r2-l1-alert", "a load error shows as its own alert, the status line still a status",
          (await alert.count()) === 1 && (await alert.isVisible()) && (await page.getAttribute("#status", "role")) === "status", await text(page, "#status"));
        // the status path alone, with no change event (a change clears the alert too since UX-255, which would hide a fault
        // in this path): the page's own status() with a good message
        await page.evaluate(async () => { const ui = await import("../lib/ui.js"); ui.status(document.getElementById("status"), "Opened by the test.", "info"); });
        check("r2-l1-alert", "the next good status clears the alert and shows the status line",
          (await page.getByRole("alert").count()) === 0 && (await page.locator("#status").isVisible()) && (await text(page, "#status")).startsWith("Opened"), await text(page, "#status"));
      },
      // UX-239/257/259: a chart is a group named by its caption or heading, and it describes the keys once (and, where
      // its marks do something, Enter).
      async "r2-l1-keys"(page) {
        const seen = await page.evaluate(() => {
          const m = document.querySelector('svg [data-mark][tabindex="0"]');
          const svg = m?.ownerSVGElement;
          const ref = (e, a) => (e?.getAttribute(a) ?? "").split(/\s+/).map((id) => document.getElementById(id)?.textContent ?? "").join(" ").trim();
          return { role: svg?.getAttribute("role"), name: svg?.getAttribute("aria-label") || ref(svg, "aria-labelledby"), desc: ref(svg, "aria-describedby"),
            hidden: document.getElementById(svg?.getAttribute("aria-describedby"))?.hidden ?? false };
        });
        check("r2-l1-keys", "a chart is a named group whose marks say how to move", seen.role === "group" && seen.name.length > 7 && seen.desc.includes("Arrow keys") && seen.desc.includes("Home and End") && seen.hidden, JSON.stringify(seen));
        const hinted = await page.evaluate(async () => {
          const ui = await import("../lib/ui.js");
          const sec = document.querySelector("main section h2")?.closest("section");
          const svg = window.d3.select(sec).append("svg").attr("id", "hint-probe");
          const dots = svg.selectAll("circle").data([1, 2]).join("circle").attr("r", 3).attr("aria-label", (d) => `point ${d}`);
          ui.bindTip(dots, (d) => [`point ${d}`], { hint: "Enter opens the run" });
          const id = svg.node().getAttribute("aria-describedby");
          const t = document.getElementById(id)?.textContent ?? "";
          svg.remove();
          return t;
        });
        check("r2-l1-keys", "a mark that does something on Enter says so", hinted.includes("Arrow keys") && hinted.includes("Enter opens the run."), hinted);
      },
      // UX-244: the notice sits after the context bar, is announced, and goes at the reader's first change.
      async "r2-l1-substituted"(page) {
        const where = await page.evaluate(() => {
          const n = document.getElementById("substituted");
          return { after: n?.previousElementSibling?.id ?? null, role: n?.getAttribute("role") ?? null };
        });
        check("r2-l1-substituted", "the notice sits after the context bar and is announced", where.after === "context" && where.role === "status" && (await text(page, "#substituted")).includes("no family nope"), JSON.stringify(where));
        await page.selectOption("#config", { index: 1 });
        await page.waitForTimeout(400);
        check("r2-l1-substituted", "the notice goes once the reader changes a choice", (await page.locator("#substituted").count()) === 0);
      },
      // UX-248: the hub names a missing folder with where it was, and the command to forget it in code style.
      async "r2-l1-hub-missing"(page) {
        const before = fs.readFileSync(registry, "utf8");
        const reg = JSON.parse(before);
        const where = path.join(path.dirname(registry), "no-such-folder");
        reg.roots.push({ id: "0123456789ab", label: "gone", path: where, added: "2026-10-31T00:00:00Z" });
        fs.writeFileSync(registry, JSON.stringify(reg));
        try {
          await page.goto(page.url().replace(/results\/index\.html.*$/, "index.html"));
          await page.waitForTimeout(800);
          const body = await text(page, "#server");
          check("r2-l1-hub-missing", "the hub gives a missing folder's path and the command, in code style",
            body.includes(`Folder gone is missing at ${where}`) && (await text(page, "#server code")) === "python -m baseagent.analytics.results roots remove gone", body);
        } finally {
          fs.writeFileSync(registry, before);
        }
        await page.goto(page.url().replace(/index\.html$/, "results/index.html"));
        await page.waitForLoadState("networkidle");
      },
      // UX-249: a folder the server can't name reads "folder (unnamed)" in the crumbs, never "folder folder".
      async "r2-l1-folder-unnamed"(page) {
        const { roots } = await page.evaluate(async () => (await fetch("../api/roots", { cache: "no-store" })).json());
        const id = roots.find((r) => r.label === "sweep")?.id;
        await page.route("**/api/roots", (r) => r.fulfill({ json: { roots: [] } }));
        await page.goto(page.url().replace(/results\/index\.html.*$/, `ensemble/index.html?manifest=${encodeURIComponent(`../api/file/${id}/manifest.json`)}`));
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(500);
        const crumbs = await text(page, "#crumbs");
        check("r2-l1-folder-unnamed", "an unnamed folder reads \"folder (unnamed)\"", crumbs.includes("folder (unnamed)") && !crumbs.includes("folder folder"), crumbs);
      },
    },
  };
}
