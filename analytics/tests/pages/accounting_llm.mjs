// Lane L-D (metaplan P4, P5): run accounting on the SYNTHETIC augmented batch (fixtures/augmented-synthetic, written by
// analytics/fixtures_gen/augmented.py). Checks that the LLM section's counts match the fixture's run records, that
// infrastructure failures stay apart from replies, that a batch of two phases is counted one phase at a time, and that
// runs excluded by a rule are listed with their rule and reason and left out of the rates unless the reader asks.
const AUG = "../fixtures/augmented-synthetic/manifest.json";
const INFRA = ["provider_or_transport_errors", "denied_before_provider"];
const REPLIES = ["successes", "usable", "no_quote"];
const FIELDS = [...INFRA, "unknown", ...REPLIES];

export function register({ check, tooltipWorks, ROOT, fs, path }) {
  const fx = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/augmented-synthetic/manifest.json"), "utf8"));
  const phases = [...new Set(fx.runs.map((r) => r.phase))].sort();
  const scoped = (cid, phase, count) => fx.runs.filter((r) => r.config_id === cid && r.phase === phase && (count || !r.excluded));
  const sum = (runs, f) => runs.reduce((a, r) => a + r.llm[f], 0);
  const P = "accounting-llm";

  async function twin(page) {
    return page.$$eval("#llm-twin tbody tr", (rs) => rs.map((r) => [...r.children].map((c) => c.textContent)));
  }
  async function countsMatch(page, phase, count, what) {
    const rows = await twin(page);
    const bad = [];
    for (const c of fx.configs) {
      const runs = scoped(c.config_id, phase, count);
      for (const f of FIELDS) {
        const row = rows.find((r) => r[1] === c.config_id && r[3] === f);
        const want = [sum(runs, f), sum(runs, "attempts")];
        if (!row || Number(row[4]) !== want[0] || Number(row[5]) !== want[1]) bad.push(`${c.config_index}/${f}: ${row?.slice(4, 6)} vs ${want}`);
      }
    }
    check(P, `LLM counts match the fixture (${what})`, bad.length === 0 && rows.length === fx.configs.length * FIELDS.length, bad.join("; "));
  }

  return {
    pages: { [P]: { url: `accounting/index.html?manifest=${AUG}` } },
    tests: {
      async [P](page) {
        check(P, "the section is headed LLM calls", (await page.textContent("#aug-h")) === "LLM calls");
        check(P, "the F7 placeholder is gone", !(await page.textContent("#augmented")).includes("doesn't read yet"));
        check(P, "two phases: the phase choice is shown", await page.isVisible("#phase") && phases.length === 2);
        check(P, "says the batch spans phases and counts one at a time", (await page.textContent("#notices")).includes("never counted together"));
        await countsMatch(page, await page.$eval("#phase", (s) => s.value), false, "default phase, exclusions apart");

        // infrastructure failures and replies are separate tables, and the twin names each field's group
        const infra = await page.$$eval("#llm-infra tbody tr", (rs) => [...new Set(rs.map((r) => r.dataset.field))].sort());
        const replies = await page.$$eval("#llm-replies tbody tr", (rs) => [...new Set(rs.map((r) => r.dataset.field))].sort());
        const rows = await twin(page);
        const groupsOk = rows.every((r) => (INFRA.includes(r[3]) ? r[2] === "infrastructure failure" : r[2] !== "infrastructure failure"));
        check(P, "infrastructure failures are kept apart from replies",
          JSON.stringify(infra) === JSON.stringify([...INFRA].sort()) && JSON.stringify(replies) === JSON.stringify([...REPLIES].sort()) && groupsOk,
          `infra ${infra}; replies ${replies}; groups ${groupsOk}`);
        check(P, "no derived 'unusable' count is shown", !rows.some((r) => /unusable/i.test(r[3])));

        // Wilson shares: the share is count / attempts
        const shareOk = rows.every((r) => Number(r[5]) === 0 || Math.abs(Number(r[6]) - Number(r[4]) / Number(r[5])) < 1e-3);
        check(P, "each share is its count over the attempts", shareOk);

        for (const p of phases) {
          await page.selectOption("#phase", p);
          await countsMatch(page, p, false, `phase ${p}`);
          const rates = await page.$$eval("#rates-twin tbody tr", (rs) => rs.map((r) => [Number(r.children[1].textContent), Number(r.children[2].textContent)]));
          const want = fx.configs.map((c) => { const rs = scoped(c.config_id, p, false); return [rs.length, rs.filter((r) => r.status !== "completed").length]; });
          check(P, `rates count phase ${p} only, exclusions left out`, JSON.stringify(rates) === JSON.stringify(want), `${JSON.stringify(rates)} vs ${JSON.stringify(want)}`);
        }
        await page.selectOption("#phase", "main");
        await page.selectOption("#excl", "count");
        await countsMatch(page, "main", true, "phase main, exclusions counted");
        check(P, "the caption says excluded runs are counted", (await page.textContent("#rates-cap")).includes("counted here"));
        await page.selectOption("#excl", "apart");
        check(P, "the caption says excluded runs are left out", (await page.textContent("#rates-cap")).includes("left out"));

        // excluded runs listed with rule and reason, and marked in the list of runs
        const ex = fx.runs.filter((r) => r.excluded);
        const listed = await page.$$eval("#excluded tbody tr", (rs) => rs.map((r) => [...r.children].map((c) => c.textContent)));
        check(P, "excluded runs are listed with their rule and reason", listed.length === ex.length &&
          ex.every((r) => listed.some((l) => l[0] === r.run_id && l[4] === `excluded by rule: ${r.excluded.rule}` && l[5] === r.excluded.reason)), JSON.stringify(listed));
        const marked = await page.$$eval("#runs > .table-wrap tbody tr", (rs) => rs.filter((r) => r.textContent.includes("excluded by rule:")).length);
        check(P, "the list of runs marks each excluded run", marked === ex.length, `${marked}`);

        // cost: the total over the runs counted (phase main, exclusions apart)
        const runsMain = fx.runs.filter((r) => r.phase === "main" && !r.excluded);
        const cost = runsMain.reduce((a, r) => a + r.llm.cost_usd, 0);
        check(P, "the cost total matches the runs counted", (await page.textContent("#llm-cost-total")).includes(`$${cost.toFixed(4)}`));

        await page.selectOption("#llm-field", "provider_or_transport_errors");
        check(P, "the chart names the field it shows", (await page.textContent("#llm-cap")).includes("provider_or_transport_errors (infrastructure failure)"));
        await tooltipWorks(P, page, "#llm-chart circle");
      },
    },
  };
}
