// Mutations for the path investigation's fixes (R1–R16): each restores one defect the walks found, and the e2e
// harness must catch it.
export function register({ edit }) {
  return [
    { name: "a disk open keeps the linked data in the address", only: "fix-disk-after-link", expect: "the address drops the linked data after a disk open",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace("if (!(opened.source instanceof UrlSource) && location.search) history.replaceState", "if (false) history.replaceState")) },
    { name: "the run's replay opens a bare trace", only: "fix-run-replay", expect: "the run's replay link carries its experiment and run",
      apply: (r) => edit(r, "run/run.js", (s) => s.replace("links.push(el(\"a\", { href: `../replay/index.html?${q}&run=${encodeURIComponent(r.run_id)}`",
        "links.push(el(\"a\", { href: `../replay/index.html?trace=${encodeURIComponent(state.url.slice(0, state.url.lastIndexOf(\"/\") + 1) + r.files.trace.path)}`")) },
    { name: "dead replay controls where there is no trace", only: "fix-no-traces", expect: "no replay controls that do nothing",
      apply: (r) => edit(r, "replay/replay.js", (s) => s.replace('$("playback").hidden = true;', "")) },
    { name: "an unknown address value is swapped silently", only: "fix-unknown-run", expect: "says when it shows something other than what the address asked",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace("if (text) document.querySelector(\"main\")?.prepend(el(\"p\", { id: \"substituted\"", "if (false) document.querySelector(\"main\")?.prepend(el(\"p\", { id: \"substituted\"")) },
    { name: "a load error is only a polite status", only: "fix-error-alert", expect: "a load error is announced as an alert",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace('node.setAttribute("role", kind === "error" ? "alert" : "status");', 'node.setAttribute("role", "status");')) },
    { name: "a missing folder reads as empty", only: "fix-missing-folder", expect: "a missing folder is named, with how to restore or forget it",
      apply: (r) => edit(r, "results/results.js", (s) => s.replace('state.root.available ? "No experiments in this folder yet." : missingFolder(state.root)', '"No experiments in this folder yet."')) },
    { name: "a withheld experiment shows Runs 0", only: "fix-withheld", expect: "a withheld experiment shows no run count",
      apply: (r) => edit(r, "results/results.js", (s) => s.replace("const shown = withheld ?", "const shown = false ?")) },
  ];
}
