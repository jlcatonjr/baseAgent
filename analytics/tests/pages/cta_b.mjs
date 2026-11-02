// e2e checks of the path calls to action, implementer B (path map 2026-11-01 §2 and §4): the experiment Summary's
// next-steps bar in each state (runs not completed, two or more families, one family, with a study, unfinished,
// withheld, unreadable via the results test), the tray's compare as the one primary, the row actions of the
// experiments, families and runs tables, the run cap's "See all runs", and Versions' "Open the latest experiment".
// Synthetic fixtures only; extra roots are registered for the length of a check and removed afterwards.
import os from "node:os";
import { spawnSync } from "node:child_process";

const REV = "experiments/20261030-000000-baseline-revision";

export function register({ check, ROOT, path, fs, registry, PY, REPO }) {
  const roots = (...a) => spawnSync(PY, ["-m", "baseagent.analytics.results", "roots", ...a], { cwd: REPO, encoding: "utf8",
    env: { ...process.env, BASEAGENT_RESULTS_REGISTRY: registry } });
  const settle = async (page, ms = 600) => { await page.waitForLoadState("networkidle"); await page.waitForTimeout(ms); };
  const hash = (root, exp = null) => `#${new URLSearchParams(exp === null ? { root } : { root, exp })}`;
  // Open an address on the results server afresh (a reload, so a root registered after the page loaded is listed).
  const open = async (page, rel) => { const u = new URL(`../${rel}`, page.url()).href; await page.goto("about:blank"); await page.goto(u); await settle(page, 900); };

  // The bar in `sel`, the visible primaries in main, and the steps that can't work.
  const bar = (page, sel) => page.evaluate((sel) => {
    const vis = (e) => e.offsetParent !== null;
    const nav = document.querySelector(`${sel} nav.next-steps`);
    const pick = (q) => [...(nav?.querySelectorAll(q) ?? [])].filter(vis).map((a) => ({ text: a.textContent, href: a.getAttribute("href"), tag: a.tagName }));
    const ctas = [...document.querySelectorAll("main .cta")].filter(vis);
    return { primary: pick(".cta.primary"), secondary: pick(".cta.secondary"), why: nav?.querySelector(".why")?.textContent ?? null,
      label: nav?.getAttribute("aria-label") ?? null,
      primaries: [...document.querySelectorAll("main .cta.primary, main a.primary")].filter(vis).length,
      dead: ctas.filter((a) => (a.tagName === "A" ? !a.getAttribute("href") : a.tagName !== "BUTTON")).map((a) => a.textContent),
      inNav: [...document.querySelectorAll("header nav .cta, #crumbs .cta, #exp-nav .cta")].length };
  }, sel);

  // Path map §4.1, 2, 3, 5: the primary's name and target, the secondary set, one primary, no dead steps.
  async function expectBar(key, page, sel, { primary, secondary, why = null }) {
    const b = await bar(page, sel);
    if (primary) {
      check(key, `the primary is "${primary[0]}"`, b.primary.length === 1 && b.primary[0].text === primary[0] && b.primary[0].tag === "A", JSON.stringify(b.primary));
      check(key, `"${primary[0]}" goes to its target`, b.primary.length === 1 && primary[1].test(decodeURIComponent(b.primary[0].href ?? "")), b.primary[0]?.href);
    } else check(key, "the bar has no primary", b.primary.length === 0, JSON.stringify(b.primary));
    const sec = b.secondary.map((s) => s.text);
    check(key, `the secondary steps are ${JSON.stringify(secondary)}`, JSON.stringify(sec) === JSON.stringify(secondary), JSON.stringify(sec));
    if (why !== null) check(key, "the reason line names the counts", (b.why ?? "") === why, b.why);
    else check(key, "no reason line", b.why === null, b.why);
    check(key, "at most one primary in main", b.primaries <= 1, `${b.primaries}`);
    check(key, "no dead steps", b.dead.length === 0, JSON.stringify(b.dead));
    check(key, "no call to action in the nav, crumbs or tabs", b.inNav === 0, `${b.inNav}`);
    if (b.label !== null) check(key, "the bar is the Next steps landmark", b.label === "Next steps", b.label);
    return b;
  }

  // Path map §4.4: every step's target loads with no console, page or network error and no error status.
  async function targetsLoad(key, page, sel) {
    const hrefs = await page.$$eval(`${sel} .cta[href]`, (as) => as.map((a) => a.href));
    for (const href of hrefs) {
      const p = await page.context().newPage();
      const errs = [];
      p.on("console", (m) => { if (["error", "warning"].includes(m.type())) errs.push(m.text()); });
      p.on("pageerror", (e) => errs.push(e.message));
      p.on("response", (r) => { if (r.status() >= 400) errs.push(`HTTP ${r.status()}: ${r.url()}`); });
      await p.goto(href);
      await settle(p, 500);
      const kind = (await p.locator("#status").count()) ? await p.getAttribute("#status", "data-kind") : null;
      check(key, `the step's target loads: ${new URL(href).pathname.split("/").slice(-2).join("/")}`, errs.length === 0 && kind !== "error", `${href} ${errs.join(" | ")}`);
      await p.close();
    }
  }

  // Path map §3 and §4.6: the row's step is a.row-action, bold, not underlined at rest, its name containing its text.
  async function rowActions(key, page, sel, what) {
    const rs = await page.$$eval(sel, (as) => as.filter((a) => a.offsetParent !== null).map((a) => {
      const s = getComputedStyle(a), r = a.getBoundingClientRect();
      return { cls: a.className, line: s.textDecorationLine, weight: Number(s.fontWeight), h: r.height, w: r.width,
        text: a.textContent, name: a.getAttribute("aria-label") ?? a.textContent };
    }));
    check(key, `${what} are row actions`, rs.length > 0 && rs.every((r) => r.cls.split(" ").includes("row-action")), JSON.stringify(rs.map((r) => r.cls)));
    check(key, `${what} are not underlined at rest`, rs.length > 0 && rs.every((r) => r.line === "none" && r.weight >= 600), JSON.stringify(rs.map((r) => `${r.line}/${r.weight}`)));
    check(key, `${what} are at least 24 px`, rs.every((r) => r.h >= 24 && r.w >= 24), JSON.stringify(rs.map((r) => `${r.w}x${r.h}`)));
    check(key, `${what}: the accessible name contains the visible text`, rs.every((r) => r.name.includes(r.text)), JSON.stringify(rs.map((r) => r.name)));
  }

  // Path map §4.6 on the Summary: every visible link in the experiment's view is a step or a row action.
  async function linkLint(key, page) {
    const loose = await page.$$eval("#detail a", (as) => as.filter((a) => a.offsetParent !== null && !a.classList.contains("cta") && !a.classList.contains("row-action")).map((a) => a.textContent));
    check(key, "every link in the Summary is a step or a row action", loose.length === 0, JSON.stringify(loose));
    const dup = await page.$$eval("main a", (as) => as.filter((a) => a.offsetParent !== null && /^All experiments in/.test(a.textContent)).length);
    check(key, "no \"All experiments in\" link beside the folder crumb", dup === 0, `${dup}`);
  }

  return {
    pages: {
      "cta-b-list": { url: "results/index.html", results: true },
      "cta-b-summary-runs": { url: `results/index.html${hash("sweep", ".")}`, results: true },
      "cta-b-summary-compare": { url: `results/index.html${hash("examples", "experiments/20261030-000000-threshold-sweep")}`, results: true },
      "cta-b-summary-one": { url: `results/index.html${hash("examples", "older/plain-batch")}`, results: true },
      "cta-b-summary-study": { url: "results/index.html", results: true },
      "cta-b-incomplete": { url: `results/index.html${hash("examples", "experiments/20261030-000000-interrupted")}`, results: true },
      "cta-b-withheld": { url: "results/index.html", results: true },
      "cta-b-cap": { url: "results/index.html", results: true },
      "cta-b-versions": { url: "versions/index.html", results: true },
    },
    tests: {
      // Results list: experiment names are row actions; the list has no step bar of its own.
      async "cta-b-list"(page) {
        await rowActions("cta-b-list", page, "#experiments tbody th a", "experiment names");
        check("cta-b-list", "the list has no primary", (await page.locator("main .cta.primary:visible").count()) === 0);
      },
      // Summary, runs not completed: Open run accounting first, with the counts; then compare, then a family.
      async "cta-b-summary-runs"(page) {
        await expectBar("cta-b-summary-runs", page, "#detail-next", { primary: ["Open run accounting", /accounting\/index\.html\?manifest=/],
          secondary: ["Compare its families", "Open the first family"], why: "8 of 16 runs did not complete: 4 stopped early (censored), 4 failed." });
        const placed = await page.evaluate(() => document.getElementById("detail-meta").nextElementSibling?.id);
        check("cta-b-summary-runs", "the bar sits directly under the summary list", placed === "detail-next", placed);
        await linkLint("cta-b-summary-runs", page);
        await targetsLoad("cta-b-summary-runs", page, "#detail-next");
      },
      // Summary, all runs completed, two families: Compare its families first; the row actions; the tray's primary.
      async "cta-b-summary-compare"(page) {
        const key = "cta-b-summary-compare";
        await expectBar(key, page, "#detail-next", { primary: ["Compare its families", /families\/index\.html\?f=.*&f=/],
          secondary: ["Open run accounting", "Open the first family"] });
        await rowActions(key, page, "#families tbody th a", "family names");
        await rowActions(key, page, "#families tbody td a", "Replay seeds cells");
        await rowActions(key, page, "#runs tbody th a", "run ids");
        const replay = await page.$$eval("#families tbody td a", (as) => as.map((a) => a.getAttribute("aria-label")));
        check(key, "Replay seeds names its family", replay.length === 2 && replay.every((l) => /^Replay seeds of /.test(l)), JSON.stringify(replay));
        const runs = await page.$$eval("#runs tbody th a", (as) => as.map((a) => a.getAttribute("aria-label")));
        check(key, "a run's step names its run", runs.length > 0 && runs.every((l) => /^Open run r\d+/.test(l)), JSON.stringify(runs));
        await linkLint(key, page);
        await targetsLoad(key, page, "#detail-next");
        // The tray with two chosen: its compare is the one primary; the Summary's steps drop to secondary.
        for (const i of [0, 1]) await page.locator("#families input[type=checkbox]").nth(i).check();
        await page.waitForTimeout(200);
        const t = await page.$eval("#compare-link", (a) => ({ cls: a.className, text: a.textContent, vis: a.offsetParent !== null }));
        check(key, "with two chosen, the tray's compare is a primary step", t.vis && t.cls.split(" ").includes("cta") && t.cls.split(" ").includes("primary") && t.text === "Compare these 2 families", JSON.stringify(t));
        await expectBar(key, page, "#detail-next", { primary: null, secondary: ["Compare its families", "Open run accounting", "Open the first family"] });
        await page.click("#clear-basket");
        await page.waitForTimeout(200);
        const back = await bar(page, "#detail-next");
        check(key, "cleared, the Summary's primary returns", back.primary.length === 1 && back.primary[0].text === "Compare its families", JSON.stringify(back.primary));
      },
      // Summary, one family: Open its family first; no Compare (it can't work with one family).
      async "cta-b-summary-one"(page) {
        await expectBar("cta-b-summary-one", page, "#detail-next", { primary: ["Open its family", /ensemble\/index\.html\?manifest=.*&config=/],
          secondary: ["Open run accounting"] });
        await targetsLoad("cta-b-summary-one", page, "#detail-next");
      },
      // Summary of an experiment with a study: Open in Versions joins the secondary steps (and only then).
      async "cta-b-summary-study"(page) {
        const key = "cta-b-summary-study";
        const add = roots("add", fs.realpathSync(path.join(ROOT, "fixtures/results-versions")), "--label", "versions");
        check(key, "the versions fixture root registers", add.status === 0, add.stderr);
        try {
          await open(page, `results/index.html${hash("versions", REV)}`);
          await expectBar(key, page, "#detail-next", { primary: ["Open run accounting", /accounting\/index\.html\?manifest=/],
            secondary: ["Open its family", "Open in Versions"],
            why: "2 of 2 runs did not complete: 2 stopped early (censored), 0 failed." });
          await targetsLoad(key, page, "#detail-next");
          await open(page, `results/index.html${hash("versions", "experiments/20261030-000000-unfiled-sweep")}`);
          await expectBar(key, page, "#detail-next", { primary: ["Open its family", /ensemble\/index\.html\?manifest=/], secondary: ["Open run accounting"] });
        } finally {
          roots("remove", "versions");
        }
      },
      // Unfinished: Back to all experiments, alone (no study); it returns to the list.
      async "cta-b-incomplete"(page) {
        const key = "cta-b-incomplete";
        await expectBar(key, page, "#detail-next", { primary: ["Back to all experiments", /^#root=[^&]+$/], secondary: [] });
        await linkLint(key, page);
        await page.click('#detail-next a.cta.primary');
        await page.waitForTimeout(400);
        check(key, "Back to all experiments returns to the list", await page.isVisible("#list-view") && !(await page.isVisible("#detail")));
      },
      // Withheld: Back to all experiments only (path map §4.5).
      async "cta-b-withheld"(page) {
        const key = "cta-b-withheld";
        const add = roots("add", fs.realpathSync(path.join(ROOT, "fixtures/results-exp1")), "--label", "exp1-imports");
        check(key, "the synthetic import folder registers", add.status === 0, add.stderr);
        try {
          await page.reload();
          await settle(page);
          await page.selectOption("#root", { label: "exp1-imports" });
          await page.waitForTimeout(600);
          await page.locator("#experiments a[href*='exp=']").first().click();
          await page.waitForTimeout(800);
          check(key, "the experiment is withheld", (await page.textContent("#detail-notices")).startsWith("This experiment is withheld ("));
          // the server lists a withheld experiment by name, folder and reason only (no study), so nothing but the way back
          await expectBar(key, page, "#detail-next", { primary: ["Back to all experiments", /^#root=[^&]+$/], secondary: [] });
          await linkLint(key, page);
          await targetsLoad(key, page, "#detail-next");
        } finally {
          roots("remove", "exp1-imports");
        }
      },
      // The run cap: its step is a secondary "See all runs" to Run accounting, beside the note, not a link in it.
      async "cta-b-cap"(page) {
        const key = "cta-b-cap";
        const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "analytics-cta-cap-")));
        const src = path.join(ROOT, "fixtures/schelling-sweep");
        fs.cpSync(path.join(src, "runs"), path.join(dir, "runs"), { recursive: true });
        const m = JSON.parse(fs.readFileSync(path.join(src, "manifest.json"), "utf8"));
        const seeds = m.design.seeds.length, COPIES = 60;   // 960 runs: 240 in the first family, over Results' 200
        m.runs = Array.from({ length: COPIES }, (_, k) => m.runs.map((r) => ({ ...r, run_id: k ? `${r.run_id}-c${k}` : r.run_id, seed: r.seed + seeds * k }))).flat();
        m.design.seeds = Array.from({ length: seeds * COPIES }, (_, i) => i + 1);
        m.counts = Object.fromEntries(Object.entries(m.counts).map(([k, v]) => [k, v * COPIES]));
        fs.writeFileSync(path.join(dir, "manifest.json"), JSON.stringify(m));
        const add = roots("add", dir, "--label", "ctacap");
        check(key, "the generated batch registers", add.status === 0, add.stderr);
        try {
          await open(page, `results/index.html${hash("ctacap", ".")}`);
          const note = await page.$eval("#runs > p", (p) => ({ text: p.textContent, links: p.querySelectorAll("a").length }));
          check(key, "the cap note is a sentence with no link in it", note.text.startsWith("Showing the first 200 of") && note.links === 0, JSON.stringify(note));
          const all = await page.$$eval("#runs a.cta", (as) => as.map((a) => ({ cls: a.className, text: a.textContent, href: decodeURIComponent(a.getAttribute("href")) })));
          check(key, "the cap's step is a secondary \"See all runs\" to Run accounting", all.length === 1 && all[0].cls === "cta secondary" &&
            all[0].text === "See all runs" && /accounting\/index\.html\?manifest=/.test(all[0].href), JSON.stringify(all));
          const b = await bar(page, "main");
          check(key, "at most one primary in main", b.primaries <= 1, `${b.primaries}`);
          await targetsLoad(key, page, "#runs");
        } finally {
          roots("remove", "ctacap");
          fs.rmSync(dir, { recursive: true, force: true });
        }
      },
      // Versions: Open the latest experiment (the head of a lineage), names as row actions, supersedes stays plain.
      async "cta-b-versions"(page) {
        const key = "cta-b-versions";
        const add = roots("add", fs.realpathSync(path.join(ROOT, "fixtures/results-versions")), "--label", "versions");
        check(key, "the versions fixture root registers", add.status === 0, add.stderr);
        try {
          await page.reload();
          await settle(page);
          await page.selectOption("#root", { label: "versions" });
          await page.waitForTimeout(700);
          await expectBar(key, page, "#next", { primary: ["Open the latest experiment", /results\/index\.html#root=[^&]+&exp=experiments\/20261030-000000-baseline-revision$/],
            secondary: [], why: "The latest: Baseline revision (Synthetic study A)." });
          const name = await page.getAttribute("#next .cta.primary", "aria-label");
          check(key, "the step names the experiment it opens", name === "Open the latest experiment, Baseline revision", name);
          await rowActions(key, page, "#studies .exp-h a", "experiment names");
          const sup = await page.$$eval("#studies p.rel a", (as) => as.map((a) => ({ cls: a.className, line: getComputedStyle(a).textDecorationLine })));
          check(key, "the in-page supersedes link stays a plain link", sup.length > 0 && sup.every((s) => s.cls === "" && s.line.includes("underline")), JSON.stringify(sup));
          await targetsLoad(key, page, "#next");
          await page.click("#next .cta.primary");
          await settle(page, 900);
          check(key, "the latest experiment opens on Results", (await page.textContent("header h1")) === "Baseline revision", await page.textContent("header h1"));
        } finally {
          roots("remove", "versions");
        }
      },
    },
  };
}
