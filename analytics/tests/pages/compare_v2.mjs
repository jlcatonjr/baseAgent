// e2e checks of the Analysis file page on baseagent-analysis/v2 (DRAFT) files (metaplan lane L-C, plan P3).
// compare-v2: the adapter's output on the synthetic ANALYSIS.json (C1-C8, several kinds, every level null).
// compare-v2-levels: a hand-written synthetic file whose intervals state two levels, one states none, plus a v1 interval.
// The panel computes nothing, so every check compares what is drawn or printed with what the file holds.
export function register({ check, tooltipWorks, ROOT, fs, path }) {
  const read = (f) => JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures", f), "utf8"));
  // The intervals the page should draw: v2's list, then a v1 `interval` (its level falling back to the file-wide one).
  const intervals = (fx) => fx.comparisons.flatMap((c) => [...(c.intervals ?? []).map((v) => ({ c, ...v })),
    ...(Array.isArray(c.interval) ? [{ c, kind: "interval", level: c.level ?? fx.method?.level ?? null, lo: c.interval[0], hi: c.interval[1] }] : [])]);
  const levelText = (l) => (l === null ? "level not stated" : `level ${Number((l * 100).toPrecision(3))}%`);
  // Words a panel that computed a verdict might print; none may appear unless the file itself has it.
  const VERDICT_WORDS = /\b(equivalent|significant|superior|inferior|non-inferior|passes|fails|confirmed|rejected|better|worse)\b/i;

  async function common(name, page, file) {
    const fx = read(file);
    const want = intervals(fx);
    const drawn = await page.$$eval("#bands g.iv", (gs) => gs.map((g) => ({ kind: g.getAttribute("data-kind"), level: g.getAttribute("data-level"),
      style: [...g.querySelectorAll("line")].map((l) => `${l.getAttribute("stroke-width")}|${l.getAttribute("stroke-dasharray")}`).join(",") })));
    check(name, "every interval in the file is drawn", drawn.length === want.length, `${drawn.length} drawn vs ${want.length} in the file`);
    const kinds = [...new Set(want.map((v) => v.kind))];
    const legend = new Set(await page.$$eval("[data-legend=kinds] [data-kind]", (s) => s.map((x) => x.getAttribute("data-kind"))));
    check(name, "every interval kind is in a legend", kinds.every((k) => legend.has(k)), `${[...legend]} vs ${kinds}`);
    const styleOf = new Map();
    drawn.forEach((d) => styleOf.set(d.kind, d.style));
    check(name, "each interval kind has its own line style", new Set(kinds.map((k) => styleOf.get(k))).size === kinds.length, JSON.stringify([...styleOf]));
    const lvls = drawn.map((d) => d.level);
    check(name, "each drawn interval carries the file's level, or none", JSON.stringify(lvls) === JSON.stringify(want.map((v) => (v.level === null ? "not stated" : String(v.level)))), JSON.stringify(lvls));
    // UX-009 (A4): a DIRECTIONAL interval (its kind's name contains "directional") that does not contain the file's
    // estimate carries a neutral "as written" flag, and only those; never an equivalence or a generic interval.
    const OUT = " As written: the estimate lies outside this interval.";
    const beyond = (v) => typeof v.c.estimate === "number" && (v.c.estimate < Math.min(v.lo, v.hi) || v.c.estimate > Math.max(v.lo, v.hi));
    const out = (v) => String(v.kind).includes("directional") && beyond(v);
    const items = await page.$$eval("#bands ul.labels li[data-kind]", (ls) => ls.map((l) => l.textContent));
    check(name, "each interval is labelled with its kind, its level and its ends as written",
      items.length === want.length && want.every((v, i) => items[i] === `${v.kind}, ${levelText(v.level)}: ${v.lo} to ${v.hi}${out(v) ? OUT : ""}`), JSON.stringify(items.slice(0, 3)));
    const flagged = await page.$$eval("#bands g.iv[data-outside]", (gs) => gs.length);
    check(name, "flags each interval that does not contain the estimate, as written", flagged === want.filter(out).length, `${flagged} vs ${want.filter(out).length}`);
    const flaggedKinds = await page.$$eval("#bands g.iv[data-outside]", (gs) => gs.map((g) => g.getAttribute("data-kind")));
    check(name, "never flags an equivalence or a generic interval", flaggedKinds.every((k) => k.includes("directional")) &&
      (name !== "compare-v2" || want.some((v) => !String(v.kind).includes("directional") && beyond(v))), JSON.stringify(flaggedKinds));
    const kindCode = await page.$$eval("[data-legend=kinds] [data-kind]", (s) => s.every((x) => x.querySelector("code")?.textContent === x.dataset.kind && x.textContent.includes(x.dataset.kind.replace(/[_-]+/g, " "))));
    check(name, "each interval kind is shown in code style with a plain-words label", kindCode);
    const text = await page.textContent("#bands");
    for (const c of fx.comparisons.filter((c) => c.verdict)) check(name, `prints the file's label "${c.verdict}" verbatim`, text.includes(`“${c.verdict}”`));
    const quoted = [...text.matchAll(/“([^”]*)”/g)].map((m) => m[1]);
    const verdicts = new Set(fx.comparisons.map((c) => c.verdict).filter(Boolean));
    const fileText = JSON.stringify(fx);
    check(name, "prints no label the file lacks", quoted.every((q) => verdicts.has(q)) &&
      !(VERDICT_WORDS.test(text) && !VERDICT_WORDS.test(fileText)), JSON.stringify(quoted.filter((q) => !verdicts.has(q))));
    for (const c of fx.comparisons) for (const q of c.qualifiers ?? []) check(name, `lists the qualifier "${q}"`, text.includes(q));
    return fx;
  }

  async function detailsTables(name, page, fx) {
    const tables = await page.$$eval("table.fields", (ts) => ts.map((t) => ({ label: t.closest("[aria-label]")?.getAttribute("aria-label"),
      keys: [...t.querySelectorAll("tbody th")].map((h) => h.textContent), values: [...t.querySelectorAll("tbody td")].map((d) => d.textContent) })));
    const withDetails = fx.comparisons.filter((c) => c.details && Object.keys(c.details).length);
    const fileWide = fx.details && Object.keys(fx.details).length ? 1 : 0;
    check(name, "a details table for each comparison with details, and one for the file", tables.length === withDetails.length + fileWide, `${tables.length}`);
    const all = [...withDetails.map((c) => c.details), ...(fileWide ? [fx.details] : [])];
    const asText = (v) => (typeof v === "string" ? v : v !== null && typeof v === "object" ? JSON.stringify(v, null, 1) : JSON.stringify(v));
    check(name, "the details tables show every field and value as written",
      all.every((d, i) => JSON.stringify(tables[i]?.keys) === JSON.stringify(Object.keys(d)) &&
        Object.values(d).every((v, j) => tables[i].values[j] === asText(v))), JSON.stringify(tables.map((t) => t.label)));
    // A comparison's fields are collapsed by default; the summary opens them from the keyboard. Left open afterwards, so
    // the harness's axe pass checks the tables too.
    const box = page.locator("details.fields-box").first();
    if (await box.count()) {
      await box.locator("summary").focus();
      await page.keyboard.press("Enter");
      check(name, "a comparison's fields open from the keyboard", await box.locator("table.fields").isVisible());
      await page.$$eval("details.fields-box", (ds) => ds.forEach((d) => { d.open = true; }));
    }
  }

  return {
    pages: {
      "compare-v2": { url: "compare/index.html?analysis=../fixtures/example.analysis.v2.json" },
      "compare-v2-levels": { url: "compare/index.html?analysis=../fixtures/example.analysis.v2-levels.json" },
    },
    tests: {
      async "compare-v2"(page) {
        const name = "compare-v2";
        check(name, "says the file is synthetic", (await page.textContent("#notices")).includes("Synthetic"));
        const fx = await common(name, page, "example.analysis.v2.json");
        check(name, "the fixture's intervals state no level (none is inferred)", intervals(fx).every((v) => v.level === null));
        check(name, "a comparison with neither estimate nor interval says so", (await page.locator("#bands .empty-state").count()) ===
          fx.comparisons.filter((c) => c.estimate === null && !(c.intervals ?? []).length).length);
        await detailsTables(name, page, fx);
        check(name, "file-wide fields are shown", await page.isVisible("#file-details"));
        await tooltipWorks(name, page, "#bands g.iv");
      },
      async "compare-v2-levels"(page) {
        const name = "compare-v2-levels";
        const fx = await common(name, page, "example.analysis.v2-levels.json");
        const levels = new Set(intervals(fx).map((v) => v.level));
        check(name, "the fixture has two stated levels and one not stated", levels.size === 3 && levels.has(null));
        await detailsTables(name, page, fx);
        await tooltipWorks(name, page, "#bands g.iv");
      },
    },
  };
}
