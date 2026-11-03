// Path calls to action, beyond the per-page checks in e2e.mjs common(): the experiment's tab strip on a narrow screen
// (UX-268). Mutations in mutations.d/cta.mjs.
export function register({ check, MAN }) {
  return {
    pages: { "cta-narrow-tabs": { url: `replay/index.html?manifest=${MAN}` } },
    tests: {
      async "cta-narrow-tabs"(page) {
        for (const w of [390, 320]) {
          await page.setViewportSize({ width: w, height: 800 });
          await page.reload();
          await page.waitForLoadState("networkidle");
          await page.waitForTimeout(500);
          const s = await page.evaluate(() => {
            const ul = document.querySelector("#exp-nav ul"), cur = ul?.querySelector('[aria-current="page"]');
            const u = ul.getBoundingClientRect(), c = cur.getBoundingClientRect();
            // each edge fades exactly when more tabs lie beyond it
            const right = ul.scrollLeft + ul.clientWidth < ul.scrollWidth - 1, left = ul.scrollLeft > 1;
            return { inView: c.left >= u.left - 1 && c.right <= u.right + 1, wide: ul.scrollWidth > ul.clientWidth + 1,
              faded: ul.classList.contains("more-right") === right && ul.classList.contains("more-left") === left && (right || left) };
          });
          check("cta-narrow-tabs", `the current tab is in view in the strip (${w} px)`, s.inView, JSON.stringify(s));
          check("cta-narrow-tabs", `a narrow tab strip fades where more tabs lie (${w} px)`, !s.wide || s.faded, JSON.stringify(s));
          // from the first tab, more lie to the right: that edge fades too
          await page.evaluate(() => { const ul = document.querySelector("#exp-nav ul"); ul.scrollLeft = 0; ul.dispatchEvent(new Event("scroll")); });
          const r = await page.evaluate(() => { const ul = document.querySelector("#exp-nav ul"); return ul.scrollWidth > ul.clientWidth + 1 ? ul.classList.contains("more-right") : true; });
          check("cta-narrow-tabs", `a narrow tab strip fades where more tabs lie (${w} px, scrolled to the start)`, r);
        }
        await page.setViewportSize({ width: 1280, height: 900 });
      },
    },
  };
}
