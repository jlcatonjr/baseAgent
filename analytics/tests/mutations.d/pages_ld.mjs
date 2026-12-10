// Lane L-D mutations (metaplan P4, P5): each breaks one guard on the accounting, families, ensemble or results page,
// and the page modules tests/pages/accounting_llm.mjs and phases.mjs must catch it.
export function register({ edit }) {
  return [
    { name: "infrastructure errors counted as unusable", only: "accounting-llm", expect: "infrastructure failures are kept apart from replies",
      apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace('{ field: "provider_or_transport_errors", group: "infra" }', '{ field: "provider_or_transport_errors", group: "replies" }')) },
    { name: "usable given a share of attempts", only: "accounting-llm", expect: "usable and no_quote are shown as counts only",
      apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace('{ field: "usable", group: "replies", countOnly: true }', '{ field: "usable", group: "replies" }')) },
    { name: "LLM counts summed over every run, ignoring the phase", only: "accounting-llm", expect: "LLM counts match the fixture",
      apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace("const runs = scoped(m.runs.filter((r) => r.config_id === c.config_id));\n    const rec", "const runs = m.runs.filter((r) => r.config_id === c.config_id);\n    const rec")) },
    { name: "excluded runs silently dropped from the list", only: "accounting-llm", expect: "excluded runs are listed with their rule and reason",
      apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace("const ex = m.runs.filter((r) => r.excluded);", "const ex = [];")) },
    { name: "phase guard removed", only: "families-phases", expect: "means use that phase's completed, non-excluded runs only",
      apply: (r) => edit(r, "families/families.js", (s) => s.replace("f.all.filter((r) => phaseOf(r) === state.phase)", "f.all")) },
    { name: "the histogram counts censored and excluded runs as completed", only: "ensemble-histogram", expect: "the histogram stacks completed runs apart",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('const full = (d) => d.run.status === "completed" && !d.run.excluded;', "const full = () => true;")) },
    { name: "phase guard removed (one family)", only: "ensemble-phases", expect: "one row per run of that phase",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace("cfgRuns.filter((r) => phaseOf(r) === state.phase)", "cfgRuns")) },
    { name: "excluded runs pooled into the families' means", only: "families-phases", expect: "means use that phase's completed, non-excluded runs only",
      apply: (r) => edit(r, "families/families.js", (s) => s.replace("f.used = f.runs.filter((r) => !r.excluded);", "f.used = f.runs;")) },
    { name: "the results page hides the phase", only: "results-phases", expect: "the families table shows each setting's phases",
      apply: (r) => edit(r, "results/results.js", (s) => s.replace('[["phase", "phase"], ', "[")) },
  ];
}
