// e2e checks for the pinned chart settings (Jim, 2026-11-02; tmp/by-week/2026-W45/pinned-controls/): on every page whose
// settings redraw the charts below (One family, Compare families, Replay, Run accounting, One run), the settings stay at
// the top of the window once scrolling would take them out of view. mutations.d/pinned.mjs proves each check.
export function register({ check, MAN, ROOT, path, fs }) {
  const sweep = JSON.parse(fs.readFileSync(path.join(ROOT, "fixtures/schelling-sweep/manifest.json"), "utf8"));
  const fam = sweep.configs.slice(0, 3).map((c) => `f=${encodeURIComponent(`${MAN}|${c.config_id}`)}`).join("&");
  const settle = async (page, ms = 300) => { await page.waitForLoadState("networkidle"); await page.waitForTimeout(ms); };
  // The pinned block's state: pinned or not, where it is, and where the page below it is.
  const state = (page) => page.evaluate(() => {
    const n = document.querySelector("[data-pin]"), h = n?.parentElement.querySelector(":scope > .pin-holder"), r = n?.getBoundingClientRect();
    // the first shown element after the settings, in the page's flow
    let below = n?.nextElementSibling;
    while (below && !below.getClientRects().length) below = below.nextElementSibling;
    below ??= n?.closest("section")?.nextElementSibling;
    return n ? { pinned: n.classList.contains("pinned"), top: r.top, bottom: r.bottom, height: r.height, width: r.width,
      holder: h?.classList.contains("pin-holder") ? h.getBoundingClientRect().height : null,
      belowAt: below ? below.getBoundingClientRect().top + scrollY : null, pad: parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0,
      count: document.querySelectorAll("[data-pin]").length, inline: n.getAttribute("style") ?? "",
      label: n.getAttribute("aria-label"), named: n.getAttribute("role") === "group",
      // the bar's first shown element holds a control: no line of text above the settings (Jim, 2026-11-02)
      lead: (() => { const f = [...n.children].find((c) => c.getClientRects().length);
        return !f || f.matches("select, input, button, label") || !!f.querySelector("select, input, button") ? null : f.outerHTML.slice(0, 120); })(),
      inner: n.scrollHeight - n.clientHeight, pinH: parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--pin-h")) || 0 } : null;
  });
  // Scroll so the settings' place is well above the window (or as far as the page goes).
  const scrollPast = (page) => page.evaluate(() => { const n = document.querySelector("[data-pin]");
    scrollTo(0, n.getBoundingClientRect().top + scrollY + n.offsetHeight + 400); });
  const PAGES = {
    "pin-one-family": { url: `ensemble/index.html?manifest=${MAN}`, grow: true, label: /^Settings for every chart below: threshold=/, change: async (page) => { await page.selectOption("#avg", "mean"); await settle(page);
      return (await page.locator('#traj path[data-line="mean"]').count()) === 1; } },
    "pin-compare": { url: `families/index.html?${fam}`, label: /^Settings for every chart below: 3 families$/, change: async (page) => { await page.selectOption("#avg", "mean"); await settle(page);
      return (await page.textContent("#traj-cap")).startsWith("Each family's mean"); } },
    // the replay is short at 900 px (its settings never leave the window), so a shorter window
    "pin-replay": { url: `replay/index.html?manifest=${MAN}`, viewport: { width: 1280, height: 600 }, inside: "#tick-label", label: /^Replay: threshold=.*: segregation$/, change: async (page) => { const before = await page.inputValue("#tick");
      // at the page's end, where a redraw that empties a chart before measuring it shortens the page: the scroll must not jump
      await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight)); await page.waitForTimeout(150);
      const y0 = await page.evaluate(() => scrollY);
      await page.click("#fwd"); await settle(page, 200);
      return (await page.inputValue("#tick")) !== before && Math.abs((await page.evaluate(() => scrollY)) - y0) < 2; } },
    "pin-accounting": { url: `accounting/index.html?manifest=${MAN}`, label: /^Scope of the rates, reasons and LLM call shares below$/, change: async (page) => { await page.selectOption("#excl", "count"); await settle(page);
      return new URL(page.url()).searchParams.get("excluded") === "count"; } },
    "pin-one-run": { url: `run/index.html?manifest=${MAN}&run=r01`, viewport: { width: 1280, height: 560 }, label: /^Every chart below shows run r0\d$/, change: async (page) => {
      const other = sweep.runs.find((r) => r.config_id === sweep.runs.find((x) => x.run_id === "r01").config_id && r.run_id !== "r01").run_id;
      await page.selectOption("#run", other); await settle(page); return new URL(page.url()).searchParams.get("run") === other; } },
  };
  const tests = {};
  for (const [P, spec] of Object.entries(PAGES)) {
    tests[P] = async (page) => {
      if (spec.viewport) { await page.setViewportSize(spec.viewport); await settle(page); }
      let s = await state(page);
      check(P, "one block of settings marked to pin, not pinned at the top of the page", s && s.count === 1 && !s.pinned, JSON.stringify(s));
      const at = s.belowAt;
      await scrollPast(page);
      await settle(page, 150);
      s = await state(page);
      check(P, "scrolled past, the settings are pinned to the top of the window", s.pinned && Math.abs(s.top) < 1 && s.height > 0, JSON.stringify(s));
      check(P, "where the settings fit, no Settings button is offered", await page.locator(".pin-open:visible").count() === 0);
      check(P, "the page below does not jump (a placeholder keeps its space)", s.holder > 0 && Math.abs(s.belowAt - at) < 1, JSON.stringify({ at, s }));
      check(P, "focus and in-page links are never left under the bar", s.pad >= s.height, JSON.stringify(s));
      check(P, "pinned, the bar is a named group saying what it governs", s.named && spec.label.test(s.label ?? ""), JSON.stringify(s.label));
      check(P, "pinned, no line of text sits above the settings", s.lead === null, String(s.lead));
      check(P, "the pinned bar never scrolls inside itself", s.inner <= 1, String(s.inner));
      // UX-304: Tab from the bar's last control on into the page: each focused element is clear of the bar
      await page.evaluate(() => { const cs = [...document.querySelectorAll("[data-pin] select, [data-pin] input, [data-pin] button")].filter((c) => !c.disabled && c.getClientRects().length); cs.at(-1)?.focus(); });
      const hidden = [];
      for (let i = 0; i < 6; i++) {
        await page.keyboard.press("Tab");
        await page.waitForTimeout(60);
        const f = await page.evaluate(() => { const a = document.activeElement, n = document.querySelector("[data-pin]");
          if (!a || a === document.body || n.contains(a)) return null;
          return { what: `${a.tagName}.${a.className?.baseVal ?? a.className}`, top: a.getBoundingClientRect().top, bar: n.classList.contains("pinned") ? n.getBoundingClientRect().bottom : 0 }; });
        if (f && f.top < f.bar - 1) hidden.push(f);
      }
      check(P, "focus moved on from the bar is never under it", hidden.length === 0, JSON.stringify(hidden));
      // UX-300: a bar that grows while pinned (a narrower window wraps it) stays measured, or unpins when too tall
      await scrollPast(page);
      await settle(page, 100);
      const vp = page.viewportSize();
      await page.setViewportSize({ width: 760, height: vp.height });
      await settle(page, 200);
      const g = await state(page);
      check(P, "grown while pinned, the bar stays measured (or unpins if too tall)", !g.pinned || (Math.abs(g.pinH - g.height) < 1 && g.inner <= 1), JSON.stringify(g));
      await page.setViewportSize(vp);
      await settle(page, 150);
      await scrollPast(page);   // the reflow moves the scroll position; scroll past the settings again
      await settle(page, 150);
      check(P, "a change in the pinned settings redraws the page, and they stay pinned", (await spec.change(page)) && (await state(page)).pinned);
      if (spec.grow) {
        // content added to the pinned bar (as a phase chooser or a note would be): it is re-measured, and a bar grown
        // past a third of the window unpins rather than cover the charts
        const add = (h) => page.evaluate((px) => { const d = document.createElement("div"); d.id = "grow-probe"; d.style.height = `${px}px`;
          document.querySelector("[data-pin]").append(d); }, h);
        const drop = () => page.evaluate(() => document.getElementById("grow-probe")?.remove());
        await add(40);
        await settle(page, 150);
        let g = await state(page);
        check(P, "content added to the pinned bar is measured at once", g.pinned && Math.abs(g.pinH - g.height) < 1 && g.pad >= g.height, JSON.stringify(g));
        await drop();
        await add(400);
        await settle(page, 150);
        g = await state(page);
        await drop();
        check(P, "a pinned bar grown past a third of the window unpins", !g.pinned, JSON.stringify(g));
        await settle(page, 100);
      }
      if (spec.inside) check(P, "what the pinned settings show stays with them", await page.evaluate((sel) => !!document.querySelector(`[data-pin] ${sel}`), spec.inside), spec.inside);
      await page.evaluate(() => scrollTo(0, 0));
      await settle(page, 150);
      s = await state(page);
      check(P, "back at the top, the settings are in their place again", !s.pinned && s.holder === 0 && !/left|width/.test(s.inline) && s.pad < 10, JSON.stringify(s));
    };
  }
  // a phone: the One family settings wrap to more than a third of the window, so they scroll away as before
  PAGES["pin-narrow"] = { url: `ensemble/index.html?manifest=${MAN}` };
  tests["pin-narrow"] = async (page) => {
    const P = "pin-narrow";
    await page.setViewportSize({ width: 390, height: 800 });
    await settle(page);
    await scrollPast(page);
    await settle(page, 150);
    const s = await state(page);
    check(P, "on a phone, settings taller than a third of the window are not pinned", !s.pinned && s.height > 800 / 3, JSON.stringify(s));
    // too tall to pin: a Settings button at the top opens them as a panel over the page (Jim, 2026-11-02)
    const opener = page.locator(".pin-open");
    const ob = await opener.evaluate((b) => ({ shown: !!b.getClientRects().length, text: b.textContent, expanded: b.getAttribute("aria-expanded"),
      controls: b.getAttribute("aria-controls"), pin: document.querySelector("[data-pin]").id, top: b.getBoundingClientRect().top, h: b.getBoundingClientRect().height }));
    check(P, "scrolled away on a phone, a Settings button at the top offers the settings", ob.shown && ob.text === "Settings" && ob.expanded === "false" &&
      ob.controls === ob.pin && ob.top >= 0 && ob.top < 20 && ob.h >= 44, JSON.stringify(ob));
    const at = await page.evaluate(() => { const n = document.querySelector("[data-pin]"); let b = n.nextElementSibling;
      while (b && !b.getClientRects().length) b = b.nextElementSibling; return b.getBoundingClientRect().top + scrollY; });
    await opener.click();
    await settle(page, 150);
    let o = await page.evaluate(() => { const n = document.querySelector("[data-pin]"), r = n.getBoundingClientRect(); let b = n.nextElementSibling;
      while (b && !b.getClientRects().length) b = b.nextElementSibling;
      return { overlay: n.classList.contains("overlay"), top: r.top, h: r.height, half: innerHeight / 2, focusIn: n.contains(document.activeElement),
        focus: document.activeElement?.id, expanded: document.querySelector(".pin-open").getAttribute("aria-expanded"),
        close: [...n.querySelectorAll(".pin-close")].filter((c) => c.getClientRects().length).map((c) => c.textContent), belowAt: b.getBoundingClientRect().top + scrollY }; });
    check(P, "it opens the settings at the top, at most half the window high, with focus in them", o.overlay && Math.abs(o.top) < 1 && o.h <= o.half + 1 &&
      o.focusIn && o.expanded === "true" && JSON.stringify(o.close) === '["Close settings"]' && Math.abs(o.belowAt - at) < 1, JSON.stringify({ o, at }));
    await page.selectOption("#avg", "mean");
    await settle(page, 300);
    check(P, "a change in the opened settings redraws the charts, and they stay open", await page.locator('#traj path[data-line="mean"]').count() === 1 &&
      await page.evaluate(() => document.querySelector("[data-pin]").classList.contains("overlay")));
    await page.focus("#avg");
    await page.keyboard.press("Escape");
    await settle(page, 150);
    o = await page.evaluate(() => ({ overlay: document.querySelector("[data-pin]").classList.contains("overlay"), focus: document.activeElement?.className,
      expanded: document.querySelector(".pin-open").getAttribute("aria-expanded"), inline: document.querySelector("[data-pin]").getAttribute("style") ?? "" }));
    check(P, "Escape closes them and puts focus back on the Settings button", !o.overlay && o.focus === "pin-open" && o.expanded === "false" && !/left|width/.test(o.inline), JSON.stringify(o));
    await opener.click();
    await settle(page, 100);
    await page.click(".pin-close");
    await settle(page, 100);
    check(P, "Close settings closes them too", !(await page.evaluate(() => document.querySelector("[data-pin]").classList.contains("overlay"))) &&
      await page.evaluate(() => document.activeElement?.className) === "pin-open");
    await page.evaluate(() => scrollTo(0, 0));
    await settle(page, 150);
    check(P, "back at the top, no Settings button", await page.locator(".pin-open:visible").count() === 0);
    // 200% zoom of 1280x900
    await page.setViewportSize({ width: 640, height: 450 });
    await settle(page);
    await scrollPast(page);
    await settle(page, 150);
    const z = await state(page);
    check(P, "at 200% zoom the settings are not pinned, and the page doesn't scroll sideways", !z.pinned &&
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), JSON.stringify(z));
  };
  return { pages: Object.fromEntries(Object.entries(PAGES).map(([k, v]) => [k, { url: v.url }])), tests };
}
