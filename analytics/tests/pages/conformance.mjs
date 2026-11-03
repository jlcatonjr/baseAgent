// e2e checks of the conformance page (lane L-F, P9): it shows every port in fixtures/conformance.json with the file's
// own verdict, counts, commit, date and source hash, and computes nothing.
export function register({ check, fs, path, ROOT }) {
  const fx = () => JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/conformance.json"), "utf8"));
  return {
    pages: { conformance: { url: "conformance/index.html?summary=../fixtures/conformance.json" } },
    tests: {
      async conformance(page) {
        const doc = fx();
        const cards = await page.$$eval("#ports article", (as) => as.map((a) => a.dataset.port));
        check("conformance", "one card per port in the file", JSON.stringify(cards) === JSON.stringify(doc.ports.map((p) => p.port)), JSON.stringify(cards));
        for (const p of doc.ports) {
          const card = page.locator(`#ports article[data-port="${p.port}"]`);
          const verdict = await card.locator(".verdict-text").textContent();
          check("conformance", `${p.port}: the verdict is the file's own`, verdict === p.verdict, `${verdict} vs ${p.verdict}`);
          const text = await card.textContent();
          // UX-113: counts carry thousands separators ("44,000"), through the shared formatter.
          const g = (n) => n.toLocaleString("en-US");
          const counts = `${g(p.draw_level.mismatches)} mismatches in ${g(p.draw_level.runs)} runs` + "|" + `${g(p.replay.mismatches)} mismatches in ${g(p.replay.streams)} streams`;
          check("conformance", `${p.port}: draw-level and replay counts match the file`, counts.split("|").every((c) => text.includes(c)), counts);
          check("conformance", `${p.port}: commit, date and source hash are shown`, [p.commit, p.date, p.source.sha256, p.source.path].every((v) => text.includes(v)));
          check("conformance", `${p.port}: the rng check is shown`, text.includes(p.rng_check.summary));
        }
        const twin = await page.$$eval("#twin tbody tr", (rs) => rs.map((r) => [r.children[0].textContent, r.children[1].textContent, Number(r.children[2].textContent), Number(r.children[4].textContent)]));
        const want = doc.ports.map((p) => [p.port, p.verdict, p.draw_level.mismatches, p.replay.mismatches]);
        check("conformance", "the table twin carries the file's verdicts and counts", JSON.stringify(twin) === JSON.stringify(want), JSON.stringify(twin));
        check("conformance", "says it computes no verdict", (await page.textContent("#notices")).includes("computes none"));
      },
    },
  };
}
