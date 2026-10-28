// Loads the one data file this page reads; the page requests nothing else (the e2e harness fails on any other request).
export async function loadData() {
  if (location.protocol === "file:") throw new Error("this page reads data/runs.json over HTTP. Serve this folder (for example python3 -m http.server) and open it at http://127.0.0.1:8000/.");
  if (!window.d3) throw new Error("D3 7.9.0 did not load from cdnjs.");
  const r = await fetch("data/runs.json", { cache: "no-store" });
  if (!r.ok) throw new Error(`data/runs.json: HTTP ${r.status}`);
  const d = await r.json();
  if (d.schema !== "unusable-replies/v1") throw new Error(`unexpected schema ${d.schema}`);
  if (d.example_data !== true || !/not Experiment 1 results$/.test(d.banner || "")) throw new Error("refusing a file that is not marked as example data");
  return d;
}
