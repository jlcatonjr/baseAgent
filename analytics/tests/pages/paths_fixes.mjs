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
        check("fix-disk-after-link", "no link points into the other experiment", (await page.locator("#links a").count()) === 0);
        await page.reload();
        await page.waitForLoadState("networkidle");
        check("fix-disk-after-link", "a reload does not reopen the other data", !(await text(page, "#status")).startsWith("Opened"), await text(page, "#status"));
      },
      // R2 (UX-215): "replay its trace" keeps the run's experiment, family, run and status in view.
      async "fix-run-replay"(page) {
        const href = await page.getByRole("link", { name: "replay its trace" }).getAttribute("href");
        check("fix-run-replay", "the run's replay link carries its experiment and run", /[?&]manifest=/.test(href) && /[?&]run=r09/.test(href), href);
        await page.getByRole("link", { name: "replay its trace" }).click();
        await page.waitForLoadState("networkidle");
        await page.waitForTimeout(500);
        const crumbs = await text(page, "#crumbs");
        check("fix-run-replay", "the run's replay keeps its run in view", crumbs.includes("run r09") && (await text(page, "#grids strong")).includes("run r09"), crumbs);
        check("fix-run-replay", "the run's replay shows its status", (await text(page, "#grids .badge")).includes("censored"));
        check("fix-run-replay", "the run's replay names no file path", !/\.json|\.\.\//.test(await text(page, "main")));
        await page.getByRole("button", { name: /Show all the seeds/ }).click();
        await page.waitForTimeout(600);
        check("fix-run-replay", "from one run, all the family's seeds are one click away", (await page.locator("#grids strong").count()) > 1);
      },
      // R3 (UX-216, UX-227): where no run saved a trace, no replay control that does nothing, and the tab says so.
      async "fix-no-traces"(page) {
        check("fix-no-traces", "no replay controls that do nothing", !(await page.locator("#play").isVisible()) && !(await page.locator("#tick").isVisible()));
        check("fix-no-traces", "the page says there is nothing to replay, and where to look", (await text(page, "#grids")).includes("nothing to replay") && (await page.locator("#grids a").count()) === 1);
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
        check("fix-error-alert", "a load error is announced as an alert", (await page.getAttribute("#status", "role")) === "alert" && (await page.getAttribute("#status", "data-kind")) === "error", await text(page, "#status"));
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
          check("fix-missing-folder", "the hub names a missing folder", (await text(page, "#server")).includes("missing: gone"), await text(page, "#server"));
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
    },
  };
}
