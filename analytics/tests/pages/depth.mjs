// Report 07 P0 (§8): the number of choices from the hub to a run. Follows the shortest route a reader can see, counting
// every choice, the folder included: Results, folder, experiment, run. The budget is 4 with several folders registered
// (the harness registers two), 3 with one. A redesign may shorten the route; it may never lengthen it.
const DEPTH_BUDGET = 4;

export function register({ check }) {
  return {
    pages: { depth: { url: "results/index.html", results: true } },
    tests: {
      async depth(page) {
        // the harness opens (and checks) Results; the route itself starts on the hub, served by the same results server
        await page.goto(new URL("../index.html", page.url()).href);
        await page.waitForLoadState("networkidle");
        let choices = 0;
        await page.click("a.primary[href='results/index.html']");
        choices++;
        await page.waitForLoadState("networkidle");
        const roots = await page.$$eval("#root option", (os) => os.length);
        if (roots > 1) {
          await page.selectOption("#root", { label: "examples" });
          choices++;
          await page.waitForLoadState("networkidle");
        }
        const exp = page.locator('#experiments a[href*="exp="]').first();
        check("depth", "Results lists an experiment to open", (await exp.count()) === 1);
        await exp.click();
        choices++;
        await page.waitForLoadState("networkidle");
        const run = page.locator('#runs a[href*="run/index.html"]').first();
        await run.waitFor({ timeout: 10000 }).catch(() => {});
        check("depth", "the experiment links straight to its runs", (await run.count()) === 1);
        await run.click();
        choices++;
        await page.waitForLoadState("networkidle");
        check("depth", "the route ends on a run", /\/run\/index\.html\?/.test(page.url()), page.url());
        check("depth", `a run is at most ${DEPTH_BUDGET} choices from the hub`, choices <= DEPTH_BUDGET, `${choices}`);
      },
    },
  };
}
