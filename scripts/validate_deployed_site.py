#!/usr/bin/env python3
"""Post-deployment Playwright E2E + screenshot validator for the live baseAgent web app.

Usage:
    python3 scripts/validate_deployed_site.py https://jlcatonjr.github.io/baseAgent/
"""
import json
import sys
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://jlcatonjr.github.io/baseAgent/"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("tmp/playwright-deployed-screenshots")
OUT.mkdir(parents=True, exist_ok=True)
ORIGIN = f"{urlparse(URL).scheme}://{urlparse(URL).netloc}"

results, console_errors, page_errors, failed_reqs, ext_reqs = [], [], [], [], []

def check(name, cond, detail=""):
    results.append({"check": name, "pass": bool(cond), "detail": detail})
    if not cond:
        print(f"FAIL: {name} — {detail}")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    page = ctx.new_page()
    page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: page_errors.append(str(e)))
    page.on("requestfailed", lambda r: failed_reqs.append(f"{r.url} ({r.failure})"))
    page.on("request", lambda r: ext_reqs.append(r.url) if not r.url.startswith(ORIGIN) and not r.url.startswith("data:") else None)

    page.goto(URL, wait_until="networkidle")
    page.wait_for_timeout(400)

    realm = page.locator("#realm-pill").inner_text()
    ver = page.locator("#ver-pill").inner_text()
    check("SES lockdown active", "SES" in realm and "LOCKED" in realm, realm)
    check("Version loaded from api.json", ver.lower().startswith("v1."), ver)
    check("Zero external requests", len(ext_reqs) == 0, str(ext_reqs))

    # Hero proof + Sugarscape dots
    page.click('[data-hero-cap="rng"]')
    check("Hero cap('rng') granted", "Granted" in page.locator("#hero-proof-out").inner_text())
    page.click('[data-hero-cap="grid"]')
    check("Hero cap('grid') CapabilityError", "CapabilityError" in page.locator("#hero-proof-out").inner_text())
    page.click('#hero-model-tabs button[data-eid="sugarscape"]')
    for _ in range(3):
        page.click("#hero-step")
    page.wait_for_timeout(150)
    page.screenshot(path=str(OUT / "01_deployed_overview_sugarscape.png"))

    # ZI Traders dual monitor
    page.click('.mode-nav button[data-view="models"]')
    page.select_option("#m-select", "zi")
    for _ in range(4):
        page.click("#m-step")
    page.wait_for_timeout(150)
    check("ZI Traders dual SVG monitor", page.locator("#m-world svg").count() == 2)
    page.screenshot(path=str(OUT / "02_deployed_zi_monitor.png"))

    # Axtell Firms dual monitor
    page.select_option("#m-select", "axtell")
    for _ in range(5):
        page.click("#m-step")
    page.wait_for_timeout(150)
    check("Axtell Firms monitor", "FIRM RANK-SIZE DISTRIBUTION" in page.locator("#m-world").inner_text().upper())
    page.screenshot(path=str(OUT / "03_deployed_axtell_monitor.png"))

    # Endowments lab
    page.click('.mode-nav button[data-view="endowments"]')
    page.select_option("#e-cap", "grid")
    page.click("#e-reach")
    page.click("#e-peek")
    page.click("#e-augment")
    log_txt = page.locator("#e-log").inner_text()
    check("Endowments CapabilityError + peek + augmented", "CapabilityError" in log_txt and "Object.isFrozen → true" in log_txt and 'original.has("model") === false' in log_txt)
    page.screenshot(path=str(OUT / "04_deployed_endowments.png"))

    # API browser
    page.click('.mode-nav button[data-view="api"]')
    page.fill("#api-q", "Agent")
    page.wait_for_timeout(150)
    check("API Browser Endo.js counterpart", "Endo.js counterpart:" in page.locator("#api-detail").inner_text())
    page.screenshot(path=str(OUT / "05_deployed_api_browser.png"))

    # Manuscripts & WASM Sandbox Visualizer & Light mode & Mobile 390px
    page.click('.mode-nav button[data-view="manuscripts"]')
    check("Manuscripts Exp 1 visible", "Stateless AI Traders" in page.locator("#ms-cards").inner_text())
    check("Manuscripts uses doc-link taxonomy (no pill links)", page.locator("#ms-cards a.btn").count() == 0 and page.locator("#ms-cards a.doc-link").count() >= 1)

    # Interactive WASM Sandbox Visualizer: zero-drift dock, zero SVG overlaps, unobstructed click, action taxonomy
    page.click('.mode-nav button[data-view="overview"]')
    page.wait_for_selector("#wasm-dock-row .dock-btn")
    page.locator("#sec-wasm-arch").scroll_into_view_if_needed()
    page.wait_for_timeout(150)

    def _dock_rects():
        return page.evaluate("""() => Array.from(document.querySelectorAll('#wasm-dock-row .dock-btn')).map(b => {
            const r = b.getBoundingClientRect();
            return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) };
        })""")

    base_r = _dock_rects()
    max_dx = max_dy = 0
    tip_hidden = True
    for nid in ("model", "endowment", "wasm", "guest", "capmgr", "tools", "ports"):
        page.locator(f'#wasm-dock-row [data-dock-node="{nid}"]').click()
        page.wait_for_timeout(60)
        if not page.evaluate("() => document.getElementById('gloss-tip').hidden"):
            tip_hidden = False
        for a, b in zip(base_r, _dock_rects()):
            max_dx = max(max_dx, abs(a["x"] - b["x"]), abs(a["w"] - b["w"]))
            max_dy = max(max_dy, abs(a["y"] - b["y"]), abs(a["h"] - b["h"]))

    svg_overlaps = page.evaluate("""() => {
        const boxes = Array.from(document.querySelectorAll('#wasm-svg .w-node:not(.w-sandbox) rect')).map(r => r.getBoundingClientRect());
        const labels = Array.from(document.querySelectorAll('#wasm-svg .w-elabel')).map(t => ({ text: t.textContent, r: t.getBoundingClientRect() }));
        return labels.filter(l => boxes.some(b => !(l.r.right < b.left || l.r.left > b.right || l.r.bottom < b.top || l.r.top > b.bottom))).map(l => l.text);
    }""")
    page.locator('#wasm-dock-row [data-dock-node="guest"]').click()
    page.mouse.move(10, 10)
    page.wait_for_timeout(150)
    check("WASM dock zero pixel drift", max_dx == 0 and max_dy == 0, f"dx={max_dx}, dy={max_dy}")
    check("WASM tooltip hidden after click", tip_hidden)
    check("WASM SVG zero edge-label overlaps", len(svg_overlaps) == 0, str(svg_overlaps))
    check("WASM inspector separates app buttons vs doc links",
          page.locator("#wasm-node-detail .action-group-app button").count() >= 1
          and page.locator("#wasm-node-detail .action-group-docs a.doc-link").count() >= 1)
    page.screenshot(path=str(OUT / "08_deployed_wasm_sandbox.png"))

    page.click("#theme-toggle")
    page.wait_for_timeout(150)
    page.screenshot(path=str(OUT / "06_deployed_light_mode.png"))
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(150)
    overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    check("Mobile 390px zero overflow", overflow <= 2, f"overflow={overflow}px")
    page.screenshot(path=str(OUT / "07_deployed_mobile_390px.png"))

    browser.close()

check("Zero console errors", len(console_errors) == 0, str(console_errors))
check("Zero page errors", len(page_errors) == 0, str(page_errors))
check("Zero failed requests", len(failed_reqs) == 0, str(failed_reqs))

passed = sum(1 for r in results if r["pass"])
print(json.dumps({"url": URL, "screenshots_dir": str(OUT), "passed": passed, "total": len(results), "failed": len(results) - passed}, indent=2))
sys.exit(0 if passed == len(results) else 1)
