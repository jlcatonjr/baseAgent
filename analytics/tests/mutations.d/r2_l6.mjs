// Mutations for round 2, lane L6 (test strength): each restores one defect the strengthened checks must catch.
export function register({ edit }) {
  return [
    // UX-250
    { name: "the run's replay is headed as something else", only: "fix-run-replay", expect: "the heading reads Replay of run r09",
      apply: (r) => edit(r, "replay/replay.js", (s) => s.replace("only ? `Replay of run ${only}`", "only ? `Replay of ${only}`")) },
    { name: "the window title gives the data's path", only: "fix-run-replay", expect: "the window title names no file path",
      apply: (r) => edit(r, "lib/context.js", (s) => s.replace('document.title = `${parts.filter(Boolean).join(" · ")} · baseAgent analytics`;',
        'document.title = `${decodeURIComponent(location.search)} · baseAgent analytics`;')) },
    // UX-251 (the tab-stop count itself is proved by paths_fixes' "every chart mark is a tab stop again")
    { name: "Esc leaves the tooltip open", only: "fix-chart-tabstop", expect: "after an arrow key the tooltip shows, and Esc hides it",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace('if (e.key === "Escape") hideTip();', "if (false) hideTip();")) },
    // UX-252
    { name: "a reload after a disk open leaves a blank page", only: "fix-disk-after-link", expect: "a reload shows the empty state, not the other data",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace('const routes = what ? el("div", { class: "routes" },', 'const routes = what ? el("div", { class: "routes", hidden: true },')) },
    { name: "One family's phase is lost on reload", only: "r2-l6-phase", expect: "the chosen phase survives a reload",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('state.phase = queryParam("phase");', "state.phase = null;")) },
    { name: "the replay speed is lost on reload", only: "r2-l6-speed", expect: "the chosen speed survives a reload",
      apply: (r) => edit(r, "replay/replay.js", (s) => s.replace('if ([...$("speed").options].some((o) => o.value === queryParam("speed"))) $("speed").value = queryParam("speed");', "")) },
    { name: "an unknown family is swapped silently", only: "r2-l6-unknown-family", expect: "an unknown family in the address is named",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace("want && want !== state.config ? `There is no family", "false ? `There is no family")) },
    // R16: the caps
    { name: "the replay draws every traced seed", only: "r2-l6-caps", expect: "the replay shows at most 8 seeds",
      apply: (r) => edit(r, "replay/replay.js", (s) => s.replace("withTrace.slice(0, MAX_STRIP)", "withTrace")) },
    { name: "the replay's cap goes unsaid", only: "r2-l6-caps", expect: "the replay says it shows the first 8",
      apply: (r) => edit(r, "replay/replay.js", (s) => s.replace("if (withTrace.length > MAX_STRIP) n.push(", "if (false) n.push(")) },
    { name: "Run accounting lists every run on screen", only: "r2-l6-caps", expect: "Run accounting lists at most 1,000 runs",
      apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace("runs.slice(0, MAX_ROWS)", "runs")) },
    { name: "Run accounting's cap goes unsaid", only: "r2-l6-caps", expect: "Run accounting says it shows the first 1,000",
      apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace("const cut = runs.length > MAX_ROWS ?", "const cut = false ?")) },
    { name: "Results lists every run on screen", only: "r2-l6-caps", expect: "Results lists at most 200 runs",
      apply: (r) => edit(r, "results/results.js", (s) => s.replace("runs.slice(0, MAX_RUN_ROWS)", "runs")) },
    { name: "Results' cap goes unsaid", only: "r2-l6-caps", expect: "Results says it shows the first 200",
      apply: (r) => edit(r, "results/results.js", (s) => s.replace("const cut = runs.length > MAX_RUN_ROWS", "const cut = false")) },
  ];
}
