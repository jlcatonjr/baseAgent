// Mutations for the pinned chart settings (tmp/by-week/2026-W45/pinned-controls/): each breaks one part of pinning, and
// the checks in pages/pinned.mjs must catch it.
export function register({ edit }) {
  const U = "lib/ui.js";
  return [
    { name: "One family's settings not marked to pin", only: "pin-one-family", expect: "one block of settings marked to pin",
      apply: (r) => edit(r, "ensemble/index.html", (s) => s.replace("    <div data-pin>\n", "    <div>\n")) },
    { name: "Run accounting's settings not marked to pin", only: "pin-accounting", expect: "one block of settings marked to pin",
      apply: (r) => edit(r, "accounting/index.html", (s) => s.replace('id="scope-controls" data-pin data-pin-label=', 'id="scope-controls" data-pin-label=')) },
    { name: "the pages never wire the pin", only: "pin-compare", expect: "scrolled past, the settings are pinned",
      apply: (r) => edit(r, U, (s) => s.replace('  for (const n of document.querySelectorAll("[data-pin]")) pinOnScroll(n);', "")) },
    { name: "it never pins", only: "pin-one-run", expect: "scrolled past, the settings are pinned",
      apply: (r) => edit(r, U, (s) => s.replace("const want = top < 0 && natural > 0", "const want = false && natural > 0")) },
    { name: "no placeholder: the page jumps up when it pins", only: "pin-one-family", expect: "the page below does not jump",
      apply: (r) => edit(r, U, (s) => s.replace("      holder.style.height = `${natural}px`;", "")) },
    { name: "no scroll padding: focus can hide under the bar", only: "pin-compare", expect: "focus and in-page links are never left under the bar",
      apply: (r) => edit(r, U, (s) => s.replace('    document.documentElement.style.setProperty("--pin-h", `${node.offsetHeight}px`);', "")) },
    { name: "it stays pinned at the top of the page", only: "pin-accounting", expect: "back at the top, the settings are in their place again",
      apply: (r) => edit(r, U, (s) => s.replace("    if (!want) { if (pinned) unpin(); return; }", "    if (!want) return;")) },
    { name: "unpinning leaves its fixed position behind", only: "pin-one-family", expect: "back at the top, the settings are in their place again",
      apply: (r) => edit(r, U, (s) => s.replace('    for (const k of ["left", "width"]) node.style.removeProperty(k);', "")) },
    { name: "a bar taller than a third of the window pins anyway (both guards gone)", only: "pin-narrow", expect: "on a phone, settings taller than a third",
      apply: (r) => edit(r, U, (s) => s.replace(" && natural <= innerHeight * PIN_MAX && !blocked;", " && !blocked;").replace("    if (pinned && node.offsetHeight > innerHeight * PIN_MAX) { blocked = [innerWidth, innerHeight]; unpin(); }\n", "")) },
    { name: "a redraw empties a chart before measuring it (the scroll jumps)", only: "pin-replay", expect: "a change in the pinned settings redraws the page, and they stay pinned",
      apply: (r) => edit(r, "lib/charts.js", (s) => s.replace("  const width = Math.max(200, node.clientWidth || 600);\n  node.replaceChildren();\n  const svg = d3.select(node)", "  node.replaceChildren();\n  const width = Math.max(200, node.clientWidth || 600);\n  const svg = d3.select(node)")) },
    // the UX audit (UX-300..304)
    { name: "UX-301: the pinned bar doesn't say what it governs", only: "pin-compare", expect: "pinned, the bar is a named group",
      apply: (r) => edit(r, U, (s) => s.replace('label.textContent = node.pinLabel?.() ?? node.dataset.pinLabel ?? "Chart settings";', 'label.textContent = "";')) },
    { name: "UX-301: Run accounting's bar loses its label", only: "pin-accounting", expect: "pinned, the bar is a named group",
      apply: (r) => edit(r, "accounting/index.html", (s) => s.replace(' data-pin-label="Scope of the rates, reasons and LLM call shares below"', "")) },
    { name: "UX-300: the pinned bar's own growth goes unmeasured", only: "pin-one-family", expect: "content added to the pinned bar is measured at once",
      apply: (r) => edit(r, U, (s) => s.replace("  ro.observe(node);", "")) },
    { name: "UX-300: a pinned bar grown too tall stays pinned", only: "pin-one-family", expect: "a pinned bar grown past a third of the window unpins",
      apply: (r) => edit(r, U, (s) => s.replace("    if (pinned && node.offsetHeight > innerHeight * PIN_MAX) { blocked = [innerWidth, innerHeight]; unpin(); }\n", "")) },
    { name: "UX-302: the tick label left outside the pinned bar", only: "pin-replay", expect: "what the pinned settings show stays with them",
      apply: (r) => edit(r, "replay/index.html", (s) => s.replace('      <p id="tick-label" class="in-pin" aria-live="off"></p>\n    </div>', '    </div>\n    <p id="tick-label" aria-live="off"></p>')) },
  ];
}
