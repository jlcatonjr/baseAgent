// Release banner (plan P2, lane L-B; metaplan C2/C4): a page opened on a manifest with a `release` field names the
// release id and its publication terms at the top of <main>. A release that states no terms is said to state none,
// "treat it as collaborators only, not for publication" (UX-104), and the default is never shown as its terms. A manifest without `release` shows no banner. UX-001: a page showing
// data of two releases names both, each with its own terms (families from each fixture), and the Analysis file page shows
// the banner when a source names a release. Fixtures: analytics/fixtures_gen/release_banner.py (synthetic; no release
// record exists for these ids).
export function register({ check, fs, path, ROOT }) {
  const fx = (name) => JSON.parse(fs.readFileSync(path.join(ROOT, `fixtures/release-banner/${name}/manifest.json`), "utf8"));
  const withTerms = fx("with-terms").release;
  const noTerms = fx("no-terms").release;
  const url = (page, name) => `${page}/index.html?manifest=../fixtures/release-banner/${name}/manifest.json`;
  const fam = (name) => `f=${encodeURIComponent(`../fixtures/release-banner/${name}/manifest.json|${fx(name).configs[0].config_id}`)}`;
  const analysis = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/example.analysis.v2-release.json"), "utf8"));

  async function banner(name, page) {
    const b = page.locator("#release-banner");
    const n = await b.count();
    check(name, "exactly one release banner", n === 1, `${n}`);
    if (!n) return null;
    const first = await page.evaluate(() => document.querySelector("main")?.firstElementChild?.id ?? "");
    check(name, "the banner is the first thing in <main>", first === "release-banner", first);
    check(name, "the banner is a note", (await b.getAttribute("role")) === "note");
    check(name, "the banner is visible", await b.isVisible());
    return (await b.textContent()).replace(/\s+/g, " ").trim();
  }

  return {
    pages: {
      "release-terms": { url: url("accounting", "with-terms") },
      "release-default": { url: url("replay", "no-terms") },
      "release-none": { url: "accounting/index.html?manifest=../fixtures/schelling-sweep/manifest.json" },
      "release-families": { url: `families/index.html?${fam("with-terms")}&${fam("no-terms")}` },
      "release-compare": { url: "compare/index.html?analysis=../fixtures/example.analysis.v2-release.json" },
    },
    tests: {
      async "release-terms"(page) {
        const text = await banner("release-terms", page);
        if (text === null) return;
        check("release-terms", "names the release id", text.includes(`Release ${withTerms.id}.`), text);
        check("release-terms", "states the manifest's publication terms", text.includes(`Terms: ${withTerms.publication}`), text);
        check("release-terms", "does not add the default terms", !/not for publication/i.test(text), text);
      },
      async "release-default"(page) {
        const text = await banner("release-default", page);
        if (text === null) return;
        check("release-default", "names the release id", text.includes(`Release ${noTerms.id} `), text);
        check("release-default", "says the release states no terms, and how to treat it",
          text.includes(`Release ${noTerms.id} states no terms; treat it as collaborators only, not for publication.`), text);
        check("release-default", "never presents the default as the release's own terms", !text.includes("Terms:"), text);
      },
      async "release-none"(page) {
        check("release-none", "no banner without a release", (await page.locator("#release-banner").count()) === 0);
        check("release-none", "the Data line says no release", (await page.textContent("#data-line")).includes("· no release ·"));
      },
      async "release-families"(page) {
        const text = await banner("release-families", page);
        if (text === null) return;
        check("release-families", "names every release on the page", text.includes(`Releases ${withTerms.id}, ${noTerms.id}.`), text);
        check("release-families", "gives each release its own terms", text.includes(`Release ${withTerms.id}. Terms: ${withTerms.publication}`) &&
          text.includes(`Release ${noTerms.id} states no terms; treat it as collaborators only, not for publication.`), text);
        check("release-families", "the default is never shown as a release's terms", (text.match(/Terms:/g) ?? []).length === 1, text);
        const line = await page.textContent("#data-line");
        check("release-families", "the Data line names both releases", line.includes(`releases ${withTerms.id}, ${noTerms.id}`), line);
      },
      async "release-compare"(page) {
        const ids = [...new Set(analysis.sources.map((x) => x.release).filter(Boolean))];
        const text = await banner("release-compare", page);
        if (text === null) return;
        check("release-compare", "a source naming a release puts it in the banner", ids.length === 1 && text.includes(`Release ${ids[0]} `), text);
        check("release-compare", "no terms are invented for it", text.includes(`Release ${ids[0]} states no terms; treat it as collaborators only, not for publication.`) &&
          !text.includes("Terms:"), text);
      },
    },
  };
}
