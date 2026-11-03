// e2e checks for the path investigation's fixes (garden-research/path-investigation.md §5, R1–R16): each check
// catches one defect the walks found, and mutations.d/paths_fixes.mjs proves it does.
import { spawnSync } from "node:child_process";

export function register({ check, MAN, ROOT, path, fs, registry, PY, REPO }) {
  const text = async (page, sel) => ((await page.locator(sel).first().innerText().catch(() => "")) || "").replace(/\s+/g, " ").trim();
  return {
    pages: {
      "fix-disk-after-link": { url: `run/index.html?manifest=${MAN}&run=r01` },
      "fix-run-replay": { url: `run/index.html?manifest=${MAN}&run=r09` },
      "fix-no-traces": { url: `replay/index.html?manifest=${MAN}&config=0804acdd8dd7e682` },
      "fix-unknown-run": { url: `run/index.html?manifest=${MAN}&run=r99` },
      "fix-error-alert": { url: `ensemble/index.html?manifest=${MAN}` },
      "fix-missing-folder": { url: "results/index.html", results: true },
      "fix-withheld": { url: "results/index.html", results: true },
      "fix-address-keeps": { url: `accounting/index.html?manifest=${MAN}` },
      "fix-names": { url: "results/index.html", results: true },
      "fix-one-family-link": { url: `families/index.html?f=${encodeURIComponent(`${MAN}|26424a9dceadbcb0`)}` },
      "fix-compare-labels": { url: `families/index.html?f=${encodeURIComponent(`${MAN}|26424a9dceadbcb0`)}&f=${encodeURIComponent("../fixtures/results-root/experiments/20261030-000000-threshold-sweep/manifest.json|7b6f3f3b9f739b38")}` },
      "fix-coincide": { url: `families/index.html?f=${encodeURIComponent("../fixtures/results-versions/experiments/20261030-000000-baseline/manifest.json|263f4856f6743753")}&f=${encodeURIComponent("../fixtures/results-versions/experiments/20261030-000000-baseline-rerun/manifest.json|263f4856f6743753")}` },
      "fix-chart-tabstop": { url: `ensemble/index.html?manifest=${MAN}` },
    },
    tests: {
      // R1 (UX-214): a folder opened from disk after a link is named as itself, and the link's data leaves the address.
      async "fix-disk-after-link"(page) {
        await page.locator("summary", { hasText: "Open other data" }).click();
        await page.locator("input[type=file][webkitdirectory]").setInputFiles(path.join(ROOT, "fixtures/results-versions/experiments/20261030-000000-baseline"));
        await page.waitForTimeout(1200);
        const data = await text(page, "#data-line");
        check("fix-disk-after-link", "disk data is named as itself, not as the linked experiment", data.includes("baseline") && !data.includes("schelling-sweep"), data);
        check("fix-disk-after-link", "the address drops the linked data after a disk open", !/[?&](manifest|run)=/.test(page.url()), page.url());
        check("fix-disk-after-link", "no link points into the other experiment", (await page.locator("#links a, #next a, #next button").count()) === 0);
        await page.reload();
        await page.waitForLoadState("networkidle");
        // UX-252: what the reader sees after the reload is the page's empty state, not merely "not Opened"
        const empty = page.getByText("No experiment is open.", { exact: false });
        check("fix-disk-after-link", "a reload shows the empty state, not the other data", (await empty.count()) === 1 && (await empty.isVisible()) &&
          !(await text(page, "#status")).startsWith("Opened") && (await page.getAttribute("#status", "data-kind")) !== "error" &&
          !(await text(page, "#data-line")).includes("schelling-sweep"), await text(page, "main"));
      },
      // R2 (UX-215): "Replay this run" (the next step that replaced "replay its trace") keeps the run's experiment, family, run and status in view.
      async "fix-run-replay"(page) {
        const href = await page.locator("#next").getByRole("link", { name: "Replay this run" }).getAttribute("href");
        check("fix-run-replay", "the run's replay link carries its experiment and run", /[?&]manifest=/.test(href) && /[?&]run=r09/.test(href), href);
        await page.locator("#next").getByRole("link", { name: "Replay this run" }).click();
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(500);
        const crumbs = await text(page, "#crumbs");
        check("fix-run-replay", "the run's replay keeps its run in view", crumbs.includes("run r09") && (await text(page, "#grids strong")).includes("run r09"), crumbs);
        check("fix-run-replay", "the run's replay shows its status", (await text(page, "#grids .badge")).includes("censored"));
        check("fix-run-replay", "the run's replay names no file path", !/\.json|\.\.\//.test(await text(page, "main")));
        // UX-250: the heading names the run, and the window title gives no path
        check("fix-run-replay", "the heading reads Replay of run r09", (await text(page, "header h1")) === "Replay of run r09", await text(page, "header h1"));
        const title = await page.title();
        check("fix-run-replay", "the window title names no file path", title.length > 0 && !/\.json|\.\.\//.test(title), title);
        await page.getByRole("button", { name: "Replay all seeds" }).click();   // a next step since the path calls to action
        await page.waitForTimeout(600);
        check("fix-run-replay", "from one run, all the family's seeds are one click away", (await page.locator("#grids strong").count()) > 1);
      },
      // R3 (UX-216, UX-227): where no run saved a trace, no replay control that does nothing, and the tab says so.
      async "fix-no-traces"(page) {
        check("fix-no-traces", "no replay controls that do nothing", !(await page.locator("#play").isVisible()) && !(await page.locator("#tick").isVisible()));
        check("fix-no-traces", "the page says there is nothing to replay, and where to look", (await text(page, "#grids")).includes("nothing to replay") && (await page.locator("#grids .empty-state .cta.primary").count()) === 1);
        check("fix-no-traces", "the replay tab says the family has no traces", (await text(page, "#exp-nav [aria-current]")).includes("(no traces)"));
        await page.selectOption("#config", { index: 0 });
        await page.waitForTimeout(600);
        check("fix-no-traces", "a family with traces brings the controls back", await page.locator("#play").isVisible());
      },
      // R4 (UX-217): an address naming what the data doesn't hold says so.
      async "fix-unknown-run"(page) {
        check("fix-unknown-run", "says when it shows something other than what the address asked", (await text(page, "#substituted")).includes("no run r99"), await text(page, "#substituted"));
        await page.goto(page.url().replace(/run\/index\.html\?.*$/, `ensemble/index.html?manifest=${encodeURIComponent(MAN)}&reporter=nope`));
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(500);
        check("fix-unknown-run", "an unknown reporter is named, not swapped silently", (await text(page, "#substituted")).includes("nope"), await text(page, "#substituted"));
      },
      // R5 (UX-223): a load error is an alert, not a polite status.
      async "fix-error-alert"(page) {
        await page.locator("summary", { hasText: "Open other data" }).click();
        await page.locator("input[type=file][webkitdirectory]").setInputFiles(path.join(ROOT, "fixtures/results-root/experiments/20261030-000000-interrupted"));
        await page.waitForTimeout(600);
        // UX-238/251: the reader's alert, found by its role, not an attribute on the status line
        const alert = page.getByRole("alert");
        check("fix-error-alert", "a load error is announced as an alert", (await alert.count()) === 1 && (await alert.isVisible()) && (await page.getAttribute("#status", "data-kind")) === "error", await text(page, "#status"));
      },
      // R6 (UX-219): a registered folder that is missing is named, with the way on.
      async "fix-missing-folder"(page) {
        const before = fs.readFileSync(registry, "utf8");
        const reg = JSON.parse(before);
        reg.roots.push({ id: "0123456789ab", label: "gone", path: path.join(path.dirname(registry), "no-such-folder"), added: "2026-10-31T00:00:00Z" });
        fs.writeFileSync(registry, JSON.stringify(reg));
        try {
          await page.goto(page.url().replace(/results\/index\.html.*$/, "index.html"));
          await page.waitForTimeout(800);
          check("fix-missing-folder", "the hub names a missing folder", (await text(page, "#server")).includes("Folder gone is missing at"), await text(page, "#server"));
          await page.goto(page.url().replace(/index\.html$/, "results/index.html#root=gone"));
          await page.waitForTimeout(900);
          const body = await text(page, "#experiments");
          check("fix-missing-folder", "a missing folder is named, with how to restore or forget it", body.includes("is missing") && body.includes("roots remove gone"), body);
        } finally {
          fs.writeFileSync(registry, before);
        }
      },
      // R7 (UX-221): a withheld experiment shows no run count that would read as measured.
      async "fix-withheld"(page) {
        const roots = (...a) => spawnSync(PY, ["-m", "baseagent.analytics.results", "roots", ...a], { cwd: REPO, encoding: "utf8", env: { ...process.env, BASEAGENT_RESULTS_REGISTRY: registry } });
        const add = roots("add", fs.realpathSync(path.join(ROOT, "fixtures/results-exp1")), "--label", "exp1-imports");
        check("fix-withheld", "the synthetic import folder registers", add.status === 0, add.stderr);
        try {
          await page.reload();
          await page.waitForLoadState("networkidle");
          await page.selectOption("#root", { label: "exp1-imports" });
          await page.waitForTimeout(600);
          await page.locator("#experiments a[href*='exp=']").first().click();
          await page.waitForTimeout(800);
          const meta = await text(page, "#detail-meta");
          check("fix-withheld", "a withheld experiment shows no run count", meta.includes("Runs withheld") && !/Runs 0|Model –|Design –/.test(meta), meta);
          check("fix-withheld", "a withheld experiment says why in one sentence", (await text(page, "#detail-notices")).startsWith("This experiment is withheld ("));
        } finally {
          roots("remove", "exp1-imports");
        }
      },
      // R8 (UX-220): Run accounting's and the replay's choices survive a reload.
      async "fix-address-keeps"(page) {
        await page.selectOption("#filter", { label: "censored" });
        await page.selectOption("#which", { index: 1 });
        const which = await page.inputValue("#which");
        await page.reload();
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(500);
        check("fix-address-keeps", "Run accounting's choices survive a reload", (await page.inputValue("#filter")) === "censored" && (await page.inputValue("#which")) === which, page.url());
        const csv = page.locator("details", { hasText: "runs (for download)" });
        await csv.locator("summary").click();
        const [dl] = await Promise.all([page.waitForEvent("download"), csv.getByRole("button", { name: "Download CSV" }).click()]);
        check("fix-address-keeps", "a download is named after its experiment", dl.suggestedFilename().startsWith("schelling-sweep-"), dl.suggestedFilename());
        await page.goto(page.url().replace(/accounting\/index\.html\?.*$/, `replay/index.html?manifest=${encodeURIComponent(MAN)}`));
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(500);
        await page.selectOption("#series", { index: 1 });
        await page.click("#fwd");
        await page.click("#fwd");
        const series = await page.inputValue("#series"), t = await page.inputValue("#tick");
        await page.reload();
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(600);
        check("fix-address-keeps", "the replay's series and time point survive a reload", (await page.inputValue("#series")) === series && (await page.inputValue("#tick")) === t, page.url());
      },
      // R9, R10, R12 (UX-222, UX-228): families by their settings; the heading names the open experiment; the filter count.
      async "fix-names"(page) {
        await page.selectOption("#root", { label: "examples" });
        await page.waitForTimeout(500);
        await page.fill("#filter", "density");
        await page.waitForTimeout(300);
        check("fix-names", "the filter's count is what is shown", /^Showing 1 of \d+ experiments \(filter: density\)\.$/.test(await text(page, "#status")), await text(page, "#status"));
        await page.fill("#filter", "");
        await page.getByRole("link", { name: "Threshold sweep", exact: true }).click();
        await page.waitForTimeout(800);
        check("fix-names", "the heading names the open experiment", (await text(page, "header h1")) === "Threshold sweep", await text(page, "header h1"));
        check("fix-names", "the folder crumb says it is a folder", (await text(page, "#crumbs")).includes("folder examples"), await text(page, "#crumbs"));
        const fams = await page.$$eval("#families tbody th a", (as) => as.map((a) => a.textContent));
        check("fix-names", "families are named by their settings alone", fams.length > 0 && fams.every((f) => !/^#|^\d+\.|\(setting/.test(f)), JSON.stringify(fams));
        check("fix-names", "the design is said in words", !(await text(page, "#detail-meta")).includes("rows:") && !(await text(page, "#detail-meta")).includes("/ ."));
      },
      // R13 (UX-218): a link naming one family shows it, and asks for another.
      async "fix-one-family-link"(page) {
        check("fix-one-family-link", "a link naming one family shows it", (await text(page, "#status")).includes("names one family") && (await page.locator('#chosen a[href*="ensemble/"]').count()) === 1, await text(page, "#status"));
      },
      // R14 (UX-225): labels fit their column, cut at the end, never at the start.
      async "fix-compare-labels"(page) {
        const cut = await page.$$eval("svg .row-label", (ts) => ts.map((t) => { const b = t.getBoundingClientRect(), s = t.ownerSVGElement.getBoundingClientRect(); return { left: b.left - s.left, text: t.textContent }; }));
        const perChart = await page.$$eval("svg", (ss) => ss.map((s) => [...s.querySelectorAll(".row-label")].map((t) => t.textContent)).filter((l) => l.length));
        check("fix-compare-labels", "no label is cut at its start", cut.length > 0 && cut.every((c) => c.left >= -1), JSON.stringify(cut));
        check("fix-compare-labels", "long labels are shortened, and still tell the rows apart", cut.some((c) => c.text.endsWith("…")) && perChart.every((l) => new Set(l).size === l.length), JSON.stringify(cut.map((c) => c.text)));
      },
      // R14 (UX-231): lines that coincide are said to.
      async "fix-coincide"(page) {
        check("fix-coincide", "lines drawn over each other are said to coincide", (await text(page, "#traj-cap")).includes("coincide"), await text(page, "#traj-cap"));
      },
      // R18 (UX-226, UX-251): a chart is one tab stop; the arrow keys move among its marks; the tooltip follows and Esc hides it.
      async "fix-chart-tabstop"(page) {
        // Real Tab presses from the top of the page: every focused mark is recorded by its chart, until focus leaves the page
        // or comes round again.
        await page.reload();   // focus starts at the top of a freshly loaded page
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(300);
        const seen = new Map();   // chart index -> marks that took focus
        await page.evaluate(() => { window.__tabbed = new Set(); });
        for (let i = 0; i < 250; i++) {
          await page.keyboard.press("Tab");
          const at = await page.evaluate(() => {
            const a = document.activeElement;
            if (!a || a === document.body || window.__tabbed.has(a)) return null;   // left the page, or came round again
            window.__tabbed.add(a);
            const svg = a.hasAttribute("data-mark") ? a.closest("svg") : null;
            return svg ? { chart: [...document.querySelectorAll("svg")].indexOf(svg), mark: [...svg.querySelectorAll("[data-mark]")].indexOf(a) } : { chart: -1 };
          });
          if (!at) break;
          if (at.chart >= 0) seen.set(at.chart, [...(seen.get(at.chart) ?? []), at.mark]);
        }
        const per = [...seen.values()].map((m) => m.length);
        check("fix-chart-tabstop", "each chart is one tab stop", per.length > 0 && per.every((n) => n === 1), JSON.stringify([...seen]));
        const mark = page.locator('svg [data-mark][tabindex="0"]').first();
        await mark.focus();
        const a = await page.evaluate(() => document.activeElement.getAttribute("aria-label"));
        await page.keyboard.press("ArrowRight");
        await page.waitForTimeout(100);
        const b = await page.evaluate(() => document.activeElement.getAttribute("aria-label"));
        check("fix-chart-tabstop", "the arrow keys move among a chart's marks", a && b && a !== b && (await page.evaluate(() => document.activeElement.hasAttribute("data-mark"))), `${a} -> ${b}`);
        const tip = page.locator("#tooltip, .tooltip").first();
        const shown = (await tip.count()) === 1 && (await tip.isVisible());
        await page.keyboard.press("Escape");
        await page.waitForTimeout(100);
        check("fix-chart-tabstop", "after an arrow key the tooltip shows, and Esc hides it", shown && !(await tip.isVisible()), `${shown}`);
      },
    },
  };
}
