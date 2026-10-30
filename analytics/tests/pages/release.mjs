// Release banner (plan P2, lane L-B; metaplan C2/C4): a page opened on a manifest with a `release` field names the
// release id and its publication terms at the top of <main>, and falls back to "collaborators only; not for
// publication" when the manifest states no terms. A manifest without `release` shows no banner. Fixtures:
// analytics/fixtures_gen/release_banner.py (synthetic; no release record exists for these ids).
export function register({ check, fs, path, ROOT }) {
  const fx = (name) => JSON.parse(fs.readFileSync(path.join(ROOT, `fixtures/release-banner/${name}/manifest.json`), "utf8"));
  const withTerms = fx("with-terms").release;
  const noTerms = fx("no-terms").release;
  const url = (page, name) => `${page}/index.html?manifest=../fixtures/release-banner/${name}/manifest.json`;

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
        check("release-default", "names the release id", text.includes(`Release ${noTerms.id}.`), text);
        check("release-default", "falls back to collaborators only, not for publication",
          text.includes("Terms: collaborators only; not for publication."), text);
      },
      async "release-none"(page) {
        check("release-none", "no banner without a release", (await page.locator("#release-banner").count()) === 0);
      },
    },
  };
}
