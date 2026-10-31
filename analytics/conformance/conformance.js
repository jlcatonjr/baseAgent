// Conformance (P9): displays a baseagent-conformance/v1 summary (metaplan C6), one card per port's evidence file.
// It computes no verdict and no count: every value is read from the file, which copies it from the committed
// evidence (experiments/harness/evidence/cda_v15_port_*.json). Text from the file is set with textContent only.
import { setTitle } from "../lib/context.js";
import { LoadError, parseJSON } from "../lib/load.js";
import { dataLine, el, fmt, initHeader, openPanel, plural, status, tableTwin } from "../lib/ui.js";

const $ = (id) => document.getElementById(id);
const HEX64 = /^[0-9a-f]{64}$/;

initHeader();
openPanel($("open"), { kinds: ["file"], params: ["summary"], statusNode: $("status"), onOpen, results: false,
  what: "whether each language port reproduces the reference market, from a conformance summary file (baseagent-conformance/v1)",
  example: "index.html?summary=../fixtures/conformance.json" });

const str = (v) => (typeof v === "string" ? v : null);
const int = (v) => (Number.isInteger(v) ? v : null);
const obj = (v) => (v !== null && typeof v === "object" && !Array.isArray(v) ? v : {});
const list = (v) => (Array.isArray(v) ? v : []);

function project(raw) {
  if (!raw || raw.schema !== "baseagent-conformance/v1") throw new LoadError("not a baseagent-conformance/v1 file");
  if (!Array.isArray(raw.ports)) throw new LoadError("the file has no ports list");
  const ports = raw.ports.map((p, i) => {
    if (!p || typeof p !== "object" || typeof p.port !== "string" || typeof p.verdict !== "string") {
      throw new LoadError(`port entry ${i} lacks a port or a verdict`);
    }
    const dl = obj(p.draw_level), rp = obj(p.replay), rng = obj(p.rng_check), src = obj(p.source);
    return { port: p.port, verdict: p.verdict, commit: str(p.commit), date: str(p.date), spec: str(p.spec),
      draw: { mismatches: int(dl.mismatches), runs: int(dl.runs), first: list(dl.first_mismatches) },
      replay: { mismatches: int(rp.mismatches), streams: int(rp.streams), first: list(rp.first_mismatches) },
      rng: { exit: int(rng.exit), summary: str(rng.summary) }, errors: list(p.errors),
      python: str(p.harness_python), record: str(p.record_sha256),
      source: { path: str(src.path) ?? "not stated", sha256: HEX64.test(src.sha256 ?? "") ? src.sha256 : null } };
  });
  return { spec: str(raw.spec), note: str(raw.note), tool: str(raw.produced_by?.tool), ports };
}

// Counts with thousands separators ("44,000"), through the shared formatter (UX-113); text as the file writes it.
const said = (v) => (v === null ? "not stated" : typeof v === "number" ? fmt(v, 4, true) : String(v));
const count = (k, n, what) => (k === null && n === null ? "not stated" : `${said(k)} mismatches in ${said(n)} ${what}`);
const firsts = (xs) => (xs.length ? el("pre", {}, el("code", { text: xs.slice(0, 5).map((x) => JSON.stringify(x)).join("\n") + (xs.length > 5 ? `\n… ${xs.length - 5} more` : "") }))
  : document.createTextNode("none listed"));

function card(p) {
  const kv = [["Draw level", count(p.draw.mismatches, p.draw.runs, "runs")], ["First draw mismatches", firsts(p.draw.first)],
    ["Replay", count(p.replay.mismatches, p.replay.streams, "streams")], ["First replay mismatches", firsts(p.replay.first)],
    ["RNG check", p.rng.exit === null && p.rng.summary === null ? "not stated" : `exit ${p.rng.exit === null ? "not stated" : String(p.rng.exit)}: ${said(p.rng.summary)}`],
    ["Errors", p.errors.length ? p.errors.map((e) => (typeof e === "string" ? e : JSON.stringify(e))).join("; ") : "none listed"],
    ["Commit", said(p.commit)], ["Date (UTC)", said(p.date)], ["Spec", said(p.spec)], ["Harness Python", said(p.python)],
    ["Source", p.source.path], ["Source sha256", said(p.source.sha256)]];
  return el("article", { "data-port": p.port, "aria-labelledby": `port-${p.port}` },
    el("h3", { id: `port-${p.port}`, text: p.port }),
    el("p", { class: "verdict" }, "Verdict, as the evidence states it: ", el("span", { class: "verdict-text", text: p.verdict })),
    el("dl", { class: "kv" }, ...kv.flatMap(([k, v]) => [el("dt", { text: k }), typeof v === "string" ? el("dd", { text: v }) : el("dd", {}, v)])));
}

async function onOpen({ source, rel, label, name }) {
  setTitle(name, "Conformance");
  const doc = project(parseJSON(await source.bytes(rel), rel));
  $("summary-panel").hidden = false;
  const commits = [...new Set(doc.ports.map((p) => p.commit).filter(Boolean))].map((c) => c.slice(0, 10));
  dataLine(name, commits.length ? `commit ${commits.join(", ")} (per port; see Ports)` : "code unknown");
  const notes = [["info", "Verdicts and counts are the evidence files' own; this page computes none. To check a row, hash its source file (shasum -a 256 PATH) and compare."]];
  if (!doc.ports.length) notes.push(["warn", "The file lists no ports."]);
  const missingHash = doc.ports.filter((p) => !p.source.sha256);
  if (missingHash.length) notes.push(["warn", `${plural(missingHash.length, "port")} without a source sha256: ${missingHash.map((p) => p.port).join(", ")}.`]);
  if (doc.note) notes.push(["info", `The file's note: ${doc.note}`]);
  $("notices").replaceChildren(...notes.map(([k, t]) => el("p", { class: `notice${k === "info" ? " info" : ""}`, text: t })));
  $("meta").replaceChildren(...[["Spec", said(doc.spec)], ["Made by", said(doc.tool)], ["File", label]]
    .flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  $("ports").replaceChildren(...doc.ports.map(card));
  const rows = doc.ports.map((p) => [p.port, p.verdict, p.draw.mismatches, p.draw.runs, p.replay.mismatches, p.replay.streams,
    p.draw.first.length, p.replay.first.length, p.rng.exit, p.rng.summary, p.errors.length, p.commit, p.date, p.source.path, p.source.sha256]);
  $("twin").replaceChildren(tableTwin({ caption: "conformance by port", filename: "conformance.csv", rows, numeric: [2, 3, 4, 5, 6, 7, 8, 10],
    columns: ["port", "verdict", "draw-level mismatches", "draw-level runs", "replay mismatches", "replay streams", "first draw mismatches listed",
      "first replay mismatches listed", "rng exit", "rng summary", "errors", "commit", "date", "source", "source sha256"] }));
  status($("status"), `${plural(doc.ports.length, "port")} from ${name}.`);
}
