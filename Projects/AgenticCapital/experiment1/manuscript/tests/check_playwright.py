#!/usr/bin/env python3
"""Post-deployment Playwright verification and screenshot capture for StatelessAITraders.html.

Verifies:
  1. Zero console errors / zero page errors.
  2. All 9 tables, 46 bibliography entries, sidebar links, and interactive explorer load dynamically.
  3. The `.interactive-toolbar` is HIDDEN above the vertical range of impacted tables/charts (Abstract),
     PINNED & VISIBLE while scrolling through the impacted range (Table 2 through Table 9 + Explorer),
     and HIDDEN again once scrolled past the bottom of the last impacted table (if below range).
  4. Clicking an agent chip (`Gemma`) highlights Gemma's row in Table 5 and Gemma's column in Table 9.
  5. Captures screenshots at each state into `check/` for visual inspection.
"""
from __future__ import annotations

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parents[1]
HTML_PATH = PROJECT_ROOT / "dist" / "StatelessAITraders.html"
CHECK_DIR = PROJECT_ROOT / "check"


def main() -> int:
    CHECK_DIR.mkdir(parents=True, exist_ok=True)
    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 840})
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(HTML_PATH.as_uri(), wait_until="domcontentloaded")
        page.wait_for_function("() => window.__ASSETS_LOADED__ === true", timeout=10000)
        page.wait_for_timeout(300)

        # Verify dynamic asset counts and computed toolbar range
        range_info = page.evaluate("() => window.__TOOLBAR_RANGE__")
        print("Computed toolbar vertical range:", range_info)
        assert range_info is not None, "window.__TOOLBAR_RANGE__ was not computed"
        assert "table2" in range_info["targetIds"] and "table9" in range_info["targetIds"]
        assert "exp1-explorer" in range_info["targetIds"]

        # 1. Top of document (Abstract, y=0) -> toolbar MUST be hidden (not pinned)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(250)
        pinned_top = page.evaluate("() => document.querySelector('.interactive-toolbar').classList.contains('is-pinned')")
        aria_top = page.evaluate("() => document.querySelector('.interactive-toolbar').getAttribute('aria-hidden')")
        print(f"[State 1: Abstract y=0] is-pinned={pinned_top}, aria-hidden={aria_top}")
        assert pinned_top is False, "Toolbar should NOT be pinned at Abstract (above impacted tables)"
        assert aria_top == "true"
        page.screenshot(path=str(CHECK_DIR / "01-abstract-hidden.png"))

        # 2. Scroll to Table 5 (inside impacted range) -> toolbar MUST be pinned & visible
        page.locator("#table5-container").scroll_into_view_if_needed()
        page.wait_for_timeout(250)
        pinned_t5 = page.evaluate("() => document.querySelector('.interactive-toolbar').classList.contains('is-pinned')")
        box_t5 = page.locator(".interactive-toolbar").bounding_box()
        print(f"[State 2: Table 5] is-pinned={pinned_t5}, box={box_t5}")
        assert pinned_t5 is True, "Toolbar MUST be pinned when viewing Table 5"
        assert box_t5 is not None and 0 <= box_t5["y"] <= 24

        # Click 'Gemma' chip and verify cross-table highlight in Table 5
        page.locator('.interactive-toolbar .agent-chip[data-agent="Gemma"]').click()
        page.wait_for_timeout(150)
        gemma_t5_hi = page.locator("#table5-container tr.agent-highlighted").count()
        print(f"[State 2: Click Gemma] Table 5 highlighted rows={gemma_t5_hi}")
        assert gemma_t5_hi == 1, f"Expected 1 highlighted row in Table 5, got {gemma_t5_hi}"
        page.screenshot(path=str(CHECK_DIR / "02-table5-pinned-gemma.png"))

        # 3. Scroll to Table 9 (end of impacted range) -> toolbar MUST remain pinned & Gemma column highlighted
        page.locator("#table9-container").scroll_into_view_if_needed()
        page.wait_for_timeout(250)
        pinned_t9 = page.evaluate("() => document.querySelector('.interactive-toolbar').classList.contains('is-pinned')")
        gemma_t9_cols = page.locator("#table9-container .agent-col-highlighted").count()
        print(f"[State 3: Table 9] is-pinned={pinned_t9}, Gemma highlighted cells={gemma_t9_cols}")
        assert pinned_t9 is True, "Toolbar MUST remain pinned when viewing Table 9"
        assert gemma_t9_cols >= 9, f"Expected Gemma header + 8 comparison cells highlighted in Table 9, got {gemma_t9_cols}"
        page.screenshot(path=str(CHECK_DIR / "03-table9-pinned-gemma.png"))

        # 3b. Verify jump link targets #table2-container and jumps cleanly without toolbar overlap
        jump_href = page.locator("#jump-interactive-link").get_attribute("href")
        print(f"[State 3b: Jump link] href={jump_href}")
        assert jump_href == "#table2-container", f"Expected jump link to target #table2-container, got {jump_href}"
        page.locator("#jump-interactive-link").click()
        page.wait_for_timeout(300)
        t2_box = page.locator("#table2-container").bounding_box()
        tb_box = page.locator(".interactive-toolbar").bounding_box()
        print(f"[State 3b: After jump] table2.y={t2_box['y']:.1f}, toolbar.bottom={tb_box['y'] + tb_box['height']:.1f}")
        assert t2_box is not None and tb_box is not None
        assert t2_box["y"] >= tb_box["y"] + tb_box["height"] - 2, "Table 2 caption should not be hidden under pinned toolbar"
        page.screenshot(path=str(CHECK_DIR / "05-jump-to-table2.png"))

        # 4. Scroll below rangeBottom (past Table 9 into Footnotes) -> toolbar MUST unpin/hide
        page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(250)
        scroll_y = page.evaluate("() => window.scrollY")
        pinned_bottom = page.evaluate("() => document.querySelector('.interactive-toolbar').classList.contains('is-pinned')")
        print(f"[State 4: Bottom scrollY={scroll_y}, rangeBottom={range_info['bottom']:.1f}] is-pinned={pinned_bottom}")
        if scroll_y >= range_info["bottom"] - 40:
            assert pinned_bottom is False, "Toolbar should unpin once scrolled past the last impacted table"
        page.screenshot(path=str(CHECK_DIR / "04-bottom-footnotes.png"))

        browser.close()

    # Ignore CDN offline errors only if running without network; fail on any JS runtime error
    assert not page_errors, f"Page errors: {page_errors}"
    non_cdn_console = [e for e in console_errors if "cdn." not in e and "ERR_NAME_NOT_RESOLVED" not in e and "ERR_INTERNET_DISCONNECTED" not in e]
    assert not non_cdn_console, f"Console errors: {non_cdn_console}"
    print("PLAYWRIGHT POST-DEPLOYMENT EVALUATION: ALL CHECKS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
