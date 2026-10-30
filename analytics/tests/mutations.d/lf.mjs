// Mutations for lane L-F's pages (versions, conformance): each breaks a copy of analytics/ in one way the page tests
// must catch.
export function register({ edit, editJSON }) {
  return [
    { name: "versions: a broken supersedes link is not flagged", only: "versions", expect: "flags the broken link",
      apply: (r) => edit(r, "versions/versions.js", (s) => s.replace("if (!p) { chain.broken = cur.supersedes; break; }", "if (!p) break;")) },
    { name: "versions: the lineage is drawn newest first", only: "versions", expect: "oldest to newest",
      apply: (r) => edit(r, "versions/versions.js", (s) => s.replace("chain.items.unshift(p);", "chain.items.push(p);")) },
    { name: "versions: a check is rounded instead of shown verbatim", only: "versions", expect: "shown verbatim",
      apply: (r) => edit(r, "versions/versions.js", (s) => s.replace('typeof v === "string" ? v : JSON.stringify(v)', 'typeof v === "number" ? v.toFixed(1) : typeof v === "string" ? v : JSON.stringify(v)')) },
    { name: "conformance: the page computes a verdict from the counts", only: "conformance", expect: "the verdict is the file's own",
      apply: (r) => {
        editJSON(r, "fixtures/conformance.json", (d) => { d.ports[0].verdict = "FAIL (as the file states it)"; return d; });
        edit(r, "conformance/conformance.js", (s) => s.replace("return { port: p.port, verdict: p.verdict,", 'return { port: p.port, verdict: int(dl.mismatches) === 0 && int(rp.mismatches) === 0 ? "PASS" : "FAIL",'));
      } },
    { name: "conformance: replay counts show the draw-level ones", only: "conformance", expect: "counts match the file",
      apply: (r) => {
        editJSON(r, "fixtures/conformance.json", (d) => { d.ports[1].replay.mismatches = 3; return d; });
        edit(r, "conformance/conformance.js", (s) => s.replace("replay: { mismatches: int(rp.mismatches)", "replay: { mismatches: int(dl.mismatches)"));
      } },
  ];
}
