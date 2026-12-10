// UX audit round 2: checks of the revisions that no other page module covers. The hidden-attribute rule, empty
// selects, the Data line's code wording and its name-not-path are checked on every page by e2e.mjs's shared checks, as
// are the dot-and-interval tick labels at 400px; the running mean by ux1.mjs (ux-running); the release banners by
// release.mjs; the cost sentence by accounting_llm.mjs; thousands separators by conformance.mjs.
//
//   ux2-phase-hidden  UX-101: on single-phase data (the Schelling sweep records no phase) the Phase control isn't shown.
//   ux2-replay        UX-101: a Schelling replay doesn't show the market's "Market of" control.
//   ux2-identity      UX-103: where the Data line names a code identity, the page gives "Commit" and "Code identity"
//                     rows (the synthetic versions fixture records an identity and no commit).
//   ux2-run-identity  UX-103, UX-112: the same on One run, and the host row reads "Host (hashed id)".
//   ux2-narrow        UX-105: at 400px each dot-and-interval row's label is on its own line(s) above it, in full, with
//                     the full label first in its mark's aria-label and at most three ticks.
//   ux2-compare       UX-106, UX-108: no "band" wording for comparisons the file ranks neither primary nor secondary,
//                     and no line-and-dot caption where the file gives no estimate and no interval.
//   ux2-phase-option  UX-111: phase options read "pilot, 4 runs", one set of brackets at most.
//   ux2-market-run    UX-110: a market's period 0 (a row with no values) is said to have none, per reporter.
//   ux2-market-family UX-110: the same on One family's "When sampled".
//   ux2-families-identity  D5: Compare families gives each family's code identity and notes when the identities
//                     differ (two synthetic versions experiments with different identities and no commit).
//   ux2-words         UX-113: no position words ("below", "above") in the pages' own sentences.
const MAN = "../fixtures/schelling-sweep/manifest.json";
const IDENT = "../fixtures/results-versions/experiments/20261030-000000-baseline-rerun/manifest.json";
const CDA = "../fixtures/cda-market/manifest.json";
const VX = "../fixtures/results-versions/experiments";
const IDFAMS = ["20261030-000000-baseline", "20261030-000000-baseline-revision"];

export function register({ check, fs, path, ROOT }) {
  const sweep = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/schelling-sweep/manifest.json"), "utf8"));
  const aug = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/augmented-synthetic/manifest.json"), "utf8"));
  const v2 = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/example.analysis.v2.json"), "utf8"));
  const fams = sweep.configs.slice(0, 3).map((c) => `f=${encodeURIComponent(`${MAN}|${c.config_id}`)}`).join("&");
  const idMan = (e) => JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/results-versions/experiments", e, "manifest.json"), "utf8"));
  const displayed = (page, sel) => page.$eval(sel, (e) => getComputedStyle(e).display !== "none" && e.offsetParent !== null);

  // The pages' own sentences: notices, captions, ledes, summaries and statuses (not tables of the file's data).
  async function ownWords(P, page) {
    const texts = await page.$$eval(".notice, figcaption, p.lede, dl.kv dd, .status, .data-line, .empty-state, .hint",
      (es) => es.filter((e) => e.offsetParent !== null).map((e) => e.textContent));
    const bad = texts.filter((t) => /\b(below|above)\b/i.test(t));
    check(P, "no position words (below, above) in the page's own sentences", bad.length === 0, bad.join(" | ").slice(0, 300));
  }

  return {
    pages: {
      "ux2-phase-hidden": { url: `ensemble/index.html?manifest=${MAN}` },
      "ux2-replay": { url: `replay/index.html?manifest=${MAN}` },
      "ux2-identity": { url: `accounting/index.html?manifest=${IDENT}` },
      "ux2-run-identity": { url: `run/index.html?manifest=${IDENT}` },
      "ux2-narrow": { url: `families/index.html?${fams}` },
      "ux2-compare": { url: "compare/index.html?analysis=../fixtures/example.analysis.v2.json" },
      "ux2-phase-option": { url: "accounting/index.html?manifest=../fixtures/augmented-synthetic/manifest.json" },
      "ux2-market-run": { url: `run/index.html?manifest=${CDA}&run=r1` },
      "ux2-market-family": { url: `ensemble/index.html?manifest=${CDA}` },
      "ux2-words": { url: `families/index.html?${fams}` },
      "ux2-families-identity": { url: `families/index.html?${IDFAMS.map((e) => `f=${encodeURIComponent(`${VX}/${e}/manifest.json|${idMan(e).configs[0].config_id}`)}`).join("&")}` },
    },
    tests: {
      async "ux2-phase-hidden"(page) {
        const P = "ux2-phase-hidden";
        check(P, "the fixture records no phase", sweep.runs.every((r) => !r.phase));
        check(P, "single-phase data: the Phase control is not shown", !(await displayed(page, "#phase-wrap")));
        check(P, "single-phase data: the Phase select is empty and not displayed", (await page.$eval("#phase", (s) => s.options.length)) === 0 &&
          !(await displayed(page, "#phase")));
        await ownWords(P, page);
      },
      async "ux2-replay"(page) {
        const P = "ux2-replay";
        check(P, "a Schelling replay shows no \"Market of\" control", !(await displayed(page, "#mrun-wrap")));
        check(P, "and no market panel", !(await displayed(page, "#market")));
      },
      async "ux2-identity"(page) {
        const P = "ux2-identity";
        const line = await page.textContent("#data-line");
        check(P, "the Data line names the code identity", / · code identity [0-9a-f]{12}/.test(line), line);
        const dts = await page.$$eval("#summary dt", (ds) => ds.map((d) => d.textContent));
        check(P, "the summary has Commit and Code identity rows, and no bare Code row", dts.includes("Commit") && dts.includes("Code identity") && !dts.includes("Code"), JSON.stringify(dts));
        await ownWords(P, page);
      },
      async "ux2-run-identity"(page) {
        const P = "ux2-run-identity";
        const dts = await page.$$eval("#record dt", (ds) => ds.map((d) => d.textContent));
        check(P, "the run record has Commit and Code identity rows", dts.includes("Commit") && dts.includes("Code identity") && !dts.includes("Code"), JSON.stringify(dts));
        check(P, "the host row reads \"Host (hashed id)\"", dts.includes("Host (hashed id)"), JSON.stringify(dts));
      },
      async "ux2-narrow"(page) {
        const P = "ux2-narrow";
        await page.setViewportSize({ width: 400, height: 900 });
        await page.waitForTimeout(500);
        const charts = await page.$$eval("svg.dot-interval", (svgs) => svgs.filter((s) => s.getBoundingClientRect().width > 0).map((s) => ({
          labels: [...s.querySelectorAll("g.row text.row-label")].map((t) => ({ text: [...t.querySelectorAll("tspan")].map((x) => x.textContent).join(" "),
            bottom: t.getBoundingClientRect().bottom, row: t.parentNode.getBoundingClientRect() })),
          dots: [...s.querySelectorAll("g.row > circle")].map((c) => ({ aria: c.getAttribute("aria-label"), top: c.getBoundingClientRect().top })),
          ticks: s.querySelectorAll(".axis .tick").length })));
        const labels = (await page.$$eval("#family-list tbody tr td:first-child", (ts) => ts.map((t) => t.textContent)));
        check(P, "two dot-and-interval charts at 400px", charts.length === 2, `${charts.length}`);
        for (const [i, c] of charts.entries()) {
          check(P, `chart ${i}: every row label is shown in full, on its own line(s)`, c.labels.length > 0 &&
            c.labels.every((l) => labels.includes(l.text)), JSON.stringify(c.labels.map((l) => l.text)));
          check(P, `chart ${i}: each label sits above its row's mark`, c.dots.every((d) => c.labels.some((l) => l.bottom <= d.top + 1)));
          check(P, `chart ${i}: each mark's aria-label starts with its full label`, c.dots.every((d) => labels.some((l) => d.aria.startsWith(`${l}, `))), JSON.stringify(c.dots.map((d) => d.aria.slice(0, 60))));
          check(P, `chart ${i}: at most three ticks`, c.ticks <= 4, `${c.ticks}`);   // d3's ticks(3) may give up to four
        }
        const cap = await page.$$eval("svg.dot-interval text.x-caption", (ts) => ts.map((t) => t.getBoundingClientRect().right - t.ownerSVGElement.getBoundingClientRect().right));
        check(P, "the axis caption wraps inside the chart", cap.every((d) => d <= 1), JSON.stringify(cap));
        await page.setViewportSize({ width: 1280, height: 900 });
        await page.waitForTimeout(400);
      },
      async "ux2-compare"(page) {
        const P = "ux2-compare";
        const ours = await page.$$eval("#bands h2, #bands figcaption, #bands caption, #bands details.twin > summary, #bands .empty-state",
          (es) => es.map((e) => e.textContent));
        const band = ours.filter((t) => /\bband\b/i.test(t));
        check(P, "no \"band\" wording for the comparisons the file doesn't rank", band.length === 0, band.join(" | ").slice(0, 300));
        check(P, "table captions name them the same way", ours.some((t) => t.startsWith("Comparisons the file does not rank as primary or secondary")));
        const bare = v2.comparisons.filter((c) => c.estimate === null && !(c.intervals ?? []).length && !c.interval);
        const figs = await page.$$eval("#bands figure", (fs) => fs.map((f) => ({ empty: f.querySelector(".empty-state")?.textContent ?? null,
          cap: f.querySelector("figcaption")?.textContent ?? null })));
        const empties = figs.filter((f) => f.empty !== null);
        check(P, "a comparison with no estimate and no interval has no caption about lines and dots", empties.length === bare.length &&
          empties.every((f) => f.cap === null), JSON.stringify(empties));
        check(P, "it says only that the file reports neither", bare.every((c) => empties.some((f) => f.empty === `The file reports no estimate and no interval for ${c.label ?? c.id}.`)),
          JSON.stringify(empties.map((f) => f.empty)));
        await ownWords(P, page);
      },
      async "ux2-phase-option"(page) {
        const P = "ux2-phase-option";
        const opts = await page.$$eval("#phase option", (os) => os.map((o) => o.textContent));
        const phases = [...new Set(aug.runs.map((r) => r.phase ?? "no phase recorded"))].sort();
        const want = phases.map((p) => { const n = aug.runs.filter((r) => (r.phase ?? "no phase recorded") === p).length; return `${p}, ${n} run${n === 1 ? "" : "s"}`; });
        check(P, "phase options read \"<phase>, <n> runs\"", JSON.stringify(opts) === JSON.stringify(want), JSON.stringify(opts));
        check(P, "one set of brackets at most", opts.every((o) => (o.match(/\(/g) ?? []).length <= 1));
        check(P, "the phase control is shown for two phases", await displayed(page, "#phase-wrap"));
      },
      async "ux2-market-run"(page) {
        const P = "ux2-market-run";
        const caps = await page.$$eval("#series figure figcaption", (cs) => cs.map((c) => c.textContent));
        check(P, "each reporter's chart says period 0 has no value for it", caps.length > 0 && caps.every((c) => c === "Period 0 has no value for this reporter."), JSON.stringify(caps.slice(0, 2)));
        const cap = await page.textContent("#series-cap");
        check(P, "the caption doesn't describe period 0 as a sample", cap.includes("period 0 has no values") && !cap.includes("t = 0 is before"), cap);
      },
      async "ux2-market-family"(page) {
        const P = "ux2-market-family";
        const sum = await page.textContent("#summary");
        check(P, "\"When sampled\" says period 0 has no value for this reporter", sum.includes("Period 0 has no value for this reporter.") && !sum.includes("t = 0 is before"), sum);
      },
      async "ux2-families-identity"(page) {
        const P = "ux2-families-identity";
        const want = IDFAMS.map((e) => idMan(e).code.identity.slice(0, 12));
        const heads = await page.$$eval("#family-list thead th", (h) => h.map((x) => x.textContent));
        const col = heads.indexOf("code identity");
        const cells = await page.$$eval("#family-list tbody tr", (rs, c) => rs.map((r) => r.children[c]?.textContent), col);
        check(P, "each family has a code identity column", col >= 0 && JSON.stringify(cells) === JSON.stringify(want), `${JSON.stringify(cells)} vs ${JSON.stringify(want)}`);
        const notes = await page.textContent("#notices");
        check(P, "the mismatch note compares code identities, not only commits", notes.includes(`The families differ in code identity: ${want.join(", ")}.`), notes);
      },
      async "ux2-words"(page) {
        await ownWords("ux2-words", page);
      },
    },
  };
}
