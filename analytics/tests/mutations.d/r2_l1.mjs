// Mutations for round 2's lane L1 (UX-238, 239, 244, 248, 249): each restores one defect, and pages/r2_l1.mjs must
// catch it.
export function register({ edit }) {
  return [
    { name: "an alert outlives the error", only: "r2-l1-alert", expect: "the next good status clears the alert",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace("  document.getElementById(id)?.remove();\n  node.hidden = kind === \"error\";", "  node.hidden = kind === \"error\";")) },
    { name: "chart marks don't say how to move", only: "r2-l1-keys", expect: "a chart is a named group whose marks say how to move",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace('sel.each(function () { this.setAttribute("aria-describedby", keysNote(this.getAttribute("data-hint"))); });', "")) },
    { name: "the keys' instruction drops the hint", only: "r2-l1-keys", expect: "a mark that does something on Enter says so",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace("const text = hint ? `${KEYS} ", "const text = false ? `${KEYS} ")) },
    { name: "a stale notice stays after a change", only: "r2-l1-substituted", expect: "the notice goes once the reader changes a choice",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace('  main.addEventListener("change", clearOnChange, { once: true });\n', "")) },
    { name: "the notice sits above the crumbs", only: "r2-l1-substituted", expect: "the notice sits after the context bar and is announced",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace('  document.getElementById("context")?.after(n);\n', "")) },
    { name: "the hub names a missing folder by label only", only: "r2-l1-hub-missing", expect: "the hub gives a missing folder's path and the command",
      apply: (r) => edit(r, "lib/hub.js", (s) => s.replace('...gone.flatMap((r) => [...missingFolderNodes(r), " "]),', "...gone.map((r) => `${r.label} is missing. `),")) },
    { name: "an unnamed folder reads \"folder folder\"", only: "r2-l1-folder-unnamed", expect: "an unnamed folder reads",
      apply: (r) => edit(r, "lib/context.js", (s) => s.replace('?? "(unnamed)"', '?? "folder"')) },
  ];
}
