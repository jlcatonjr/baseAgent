// Loads the one data file this page reads; the page requests nothing else (the e2e harness fails on any other request).
export async function loadData() {
  if (location.protocol === "file:") throw new Error("this page reads data/contrasts.json over HTTP. Serve this folder (for example python3 -m http.server) and open it at http://127.0.0.1:8000/.");
  if (!window.d3) throw new Error("D3 7.9.0 did not load from cdnjs.");
  const r = await fetch("data/contrasts.json", { cache: "no-store" });
  if (!r.ok) throw new Error(`data/contrasts.json: HTTP ${r.status}`);
  const d = await r.json();
  if (d.schema !== "contrast-panel/v1") throw new Error(`unexpected schema ${d.schema}`);
  if (!Array.isArray(d.models) || !d.models.every(m => m.synthetic === true)) throw new Error("refusing a record that is not a synthetic fixture");
  return d;
}
