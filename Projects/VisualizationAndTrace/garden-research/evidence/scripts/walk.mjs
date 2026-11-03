// Shared harness for the path walkthroughs: each journey is a list of steps; at every step it records orientation cues
// (title, h1, breadcrumb, current tab, focus), next-step cues (main-area links and buttons in the first screen), the
// status line, errors, and a screenshot. Synthetic fixtures on the review server only.
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE + "/index.mjs");
import fs from "node:fs";
export const OUT = new URL(".", import.meta.url).pathname;
export const B = "http://127.0.0.1:8765/";
export const FX = new URL("../../../../../analytics/fixtures/", import.meta.url).pathname;
export const browser = await chromium.launch();
export const log = [];
fs.mkdirSync(OUT + "walk", { recursive: true });

export async function journey(id, title, fn, { width = 1280, height = 900, scheme = "light", storage = null } = {}) {
  const ctx = await browser.newContext({ viewport: { width, height }, colorScheme: scheme, acceptDownloads: true });
  const page = await ctx.newPage();
  if (storage) await page.addInitScript((s) => { for (const [k, v] of Object.entries(s)) localStorage.setItem(k, v); }, storage);
  const errors = [];
  page.on("console", (m) => { if (["error", "warning"].includes(m.type())) errors.push(`console: ${m.text()}`); });
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("response", (r) => { if (r.status() >= 400) errors.push(`HTTP ${r.status()} ${r.url().replace(B, "")}`); });
  const J = { id, title, width, scheme, steps: [], notes: [] };
  let n = 0;
  const step = async (label, action, { shot = true, full = false } = {}) => {
    const before = errors.length;
    let failed = null;
    try { if (action) await action(page); await page.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {}); await page.waitForTimeout(450); }
    catch (e) { failed = e.message.split("\n")[0]; }
    const d = await page.evaluate(() => {
      const vis = (e) => { const s = getComputedStyle(e), r = e.getBoundingClientRect(); return s.display !== "none" && s.visibility !== "hidden" && r.width > 0 && r.height > 0; };
      const t = (s) => { const e = document.querySelector(s); return e && vis(e) ? e.innerText.trim().replace(/\s+/g, " ").slice(0, 200) : null; };
      const nm = (e) => (e.getAttribute("aria-label") || (e.labels && e.labels[0] && e.labels[0].innerText) || e.innerText || e.value || "").trim().replace(/\s+/g, " ").slice(0, 70);
      const next = [...document.querySelectorAll("main a[href], main button, main select, main input, main summary")].filter(vis)
        .filter((e) => e.getBoundingClientRect().top < innerHeight && !e.closest("svg")).map((e) => `${e.tagName.toLowerCase()}:${nm(e)}`).slice(0, 25);
      const f = document.activeElement;
      return { url: location.href.replace(location.origin + "/", ""), title: document.title, h1: t("h1"), h2first: t("main h2:not(.visually-hidden)"),
        crumbs: t("#crumbs"), tab: document.querySelector("#exp-nav [aria-current]")?.textContent ?? null,
        siteTab: [...document.querySelectorAll("header a[aria-current]")].map((a) => a.textContent.trim()).join(","),
        status: t("#status"), alert: t('[role="alert"]'), dataLine: t("#data-line"), focus: f && f !== document.body ? `${f.tagName.toLowerCase()}:${nm(f)}` : "body",
        scrollY: Math.round(scrollY), height: document.body.scrollHeight, next };
    });
    n++;
    const file = `${id}-${String(n).padStart(2, "0")}.png`;
    if (shot) await page.screenshot({ path: `${OUT}walk/${file}`, fullPage: full });
    J.steps.push({ n, label, failed, ...d, errors: errors.slice(before), shot: shot ? file : null });
    return d;
  };
  const note = (s) => J.notes.push(s);
  try { await fn(page, step, note); } catch (e) { J.notes.push(`journey aborted: ${e.message.split("\n")[0]}`); }
  log.push(J);
  await ctx.close();
}

export async function done(name) {
  fs.writeFileSync(`${OUT}${name}.json`, JSON.stringify(log, null, 1));
  await browser.close();
  for (const j of log) {
    console.log(`\n### ${j.id} ${j.title} (${j.width}px ${j.scheme})`);
    for (const s of j.steps) console.log(`${s.n}. ${s.label}${s.failed ? ` FAILED: ${s.failed}` : ""} | h1=${s.h1} | crumbs=${s.crumbs} | tab=${s.tab} | status=${(s.status || "").slice(0, 90)}${s.alert ? ` | ALERT=${s.alert}` : ""} | focus=${s.focus}${s.errors.length ? ` | ERR=${s.errors.join("; ")}` : ""}`);
    for (const x of j.notes) console.log(`   note: ${x}`);
  }
}
