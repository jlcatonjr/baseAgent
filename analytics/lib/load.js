// Loading, under least authority (report 06 §7.3). A page reads only:
//   * files the reader hands it (a file picker, a folder picker, or a drop), or
//   * a same-origin URL given as a RELATIVE ?manifest= / ?trace= / ?analysis= parameter, and the files that the
//     manifest lists, which must resolve inside the manifest's own folder.
// Every file a manifest lists is checked against its sha256 and size before it is used; a mismatch stops the page.
// Each loader keeps only the fields the pages use (an allowlist) and refuses an unknown `schema`.

// plain names joined by "/": no empty part and no part starting with "." (so no "..", no hidden names)
export const SAFE_REL = /^[A-Za-z0-9_\-][A-Za-z0-9_.\-]*(?:\/[A-Za-z0-9_\-][A-Za-z0-9_.\-]*)*$/;
const HEX64 = /^[0-9a-f]{64}$/;
export const STATUSES = ["completed", "censored", "failed"];

export class LoadError extends Error {}

export class UrlSource {
  constructor(fileUrl) {
    const u = new URL(fileUrl, location.href);
    if (u.origin !== location.origin) throw new LoadError("only files from this page's own site can be opened by URL");
    this.base = new URL(".", u);
    this.first = u.pathname.slice(this.base.pathname.length);
    this.label = u.pathname;
  }
  async bytes(rel) {
    if (!SAFE_REL.test(rel)) throw new LoadError(`refusing the path ${JSON.stringify(rel)}`);
    const u = new URL(rel, this.base);
    if (u.origin !== location.origin || !u.pathname.startsWith(this.base.pathname)) {
      throw new LoadError(`refusing ${rel}: it is outside the manifest's folder`);
    }
    const r = await fetch(u, { credentials: "same-origin", cache: "no-store" });
    if (!r.ok) throw new LoadError(`${rel}: HTTP ${r.status}`);
    return new Uint8Array(await r.arrayBuffer());
  }
}

export class FileSource {
  // `files` from <input type=file> (with or without webkitdirectory) or a drop. With a folder, paths are relative to
  // the chosen folder (its own name is dropped).
  constructor(files) {
    this.map = new Map();
    for (const f of files) {
      const rel = f.webkitRelativePath ? f.webkitRelativePath.split("/").slice(1).join("/") : f.name;
      this.map.set(rel, f);
    }
    this.label = files.length ? (files[0].webkitRelativePath || files[0].name).split("/")[0] : "";
  }
  has(rel) { return this.map.has(rel); }
  names() { return [...this.map.keys()]; }
  async bytes(rel) {
    if (!SAFE_REL.test(rel)) throw new LoadError(`refusing the path ${JSON.stringify(rel)}`);
    const f = this.map.get(rel);
    if (!f) throw new LoadError(`${rel} is not among the files you opened`);
    return new Uint8Array(await f.arrayBuffer());
  }
}

export function queryParam(name) {
  const v = new URLSearchParams(location.search).get(name);
  if (v === null) return null;
  if (/^[a-z][a-z0-9+.-]*:/i.test(v) || v.startsWith("//") || v.startsWith("/")) {
    throw new LoadError(`?${name}= must be a relative path on this site`);
  }
  return v;
}

// The results server's JSON API (python -m baseagent.analytics.results serve), from a page one folder below analytics/.
// A 404 on "roots" means no server answered (the page was opened from a static server): Error("no-server").
export async function api(path) {
  const r = await fetch(`../api/${path}`, { cache: "no-store" });
  if (!r.ok) throw new Error(r.status === 404 && path === "roots" ? "no-server" : `the server answered ${r.status}`);
  return r.json();
}

export async function sha256(bytes) {
  const d = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export function parseJSON(bytes, what) {
  try {
    return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
  } catch {
    throw new LoadError(`${what} is not valid UTF-8 JSON`);
  }
}

// A file a manifest lists: {path, sha256, bytes}. Read it, check it, parse it.
export async function readListed(source, ref, what) {
  if (!ref || !SAFE_REL.test(ref.path) || !HEX64.test(ref.sha256)) throw new LoadError(`${what}: malformed file entry`);
  const b = await source.bytes(ref.path);
  if (b.length !== ref.bytes || (await sha256(b)) !== ref.sha256) {
    throw new LoadError(`${ref.path} differs from the sha256 the manifest records; it was not used`);
  }
  return parseJSON(b, ref.path);
}

const need = (cond, msg) => { if (!cond) throw new LoadError(msg); };
const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

// A run's `turn_paths` (baseagent/analytics/speed.py: the gains realized by the end of each turn of each period), or
// null when it has none or any part is malformed: {turns, max_gains, gains: [[G(1)..G(T)] per period], stop_turn: [..]}.
const isNum = (v) => typeof v === "number" && Number.isFinite(v);
function projectTurnPaths(tp) {
  if (!isObj(tp) || !Number.isInteger(tp.turns) || tp.turns < 1 || !isNum(tp.max_gains) || tp.max_gains <= 0) return null;
  if (!Array.isArray(tp.gains) || !Array.isArray(tp.stop_turn) || !tp.gains.length || tp.gains.length !== tp.stop_turn.length) return null;
  const ok = tp.gains.every((g, j) => Array.isArray(g) && g.length === tp.turns && g.every(isNum)
    && Number.isInteger(tp.stop_turn[j]) && tp.stop_turn[j] >= 1 && tp.stop_turn[j] <= tp.turns);
  return ok ? { turns: tp.turns, max_gains: tp.max_gains, gains: tp.gains.map((g) => g.slice()), stop_turn: tp.stop_turn.slice() } : null;
}

// baseagent-manifest/v1 -> the fields the pages use.
export function projectManifest(m) {
  need(isObj(m) && m.schema === "baseagent-manifest/v1", "not a baseagent-manifest/v1 file");
  need(Array.isArray(m.runs) && Array.isArray(m.configs) && isObj(m.declaration), "manifest lacks runs, configs or declaration");
  const runs = m.runs.map((r, i) => {
    need(isObj(r) && STATUSES.includes(r.status), `run ${i}: unknown status`);
    return {
      run_id: String(r.run_id), config_id: String(r.config_id), config_index: r.config_index, seed: r.seed,
      status: r.status, reason: String(r.reason ?? ""), error: isObj(r.error) ? {
        type: String(r.error.type ?? ""), message: String(r.error.message ?? ""), where: r.error.where ?? null } : null,
      steps_requested: r.steps_requested, steps_done: r.steps_done, wall_s: r.wall_s, params: isObj(r.params) ? r.params : {},
      port: String(r.port ?? ""), commit: r.code?.commit ?? null, host_id: r.host?.id ?? null,
      augmented: r.augmented === true, files: isObj(r.files) ? r.files : {}, outputs: isObj(r.outputs) ? r.outputs : {},
      // metaplan C1 (all optional)
      phase: typeof r.phase === "string" ? r.phase : null, tier: typeof r.tier === "string" ? r.tier : null,
      cohort: Number.isInteger(r.cohort) ? r.cohort : null,
      excluded: isObj(r.excluded) ? { rule: String(r.excluded.rule ?? ""), reason: r.excluded.reason == null ? null : String(r.excluded.reason) } : null,
      time_unit: r.time_unit === "period" ? "period" : "tick",
      periods: isObj(r.periods) && Array.isArray(r.periods.columns) && Array.isArray(r.periods.rows) ? { columns: r.periods.columns.map(String), rows: r.periods.rows } : null,
      reference: isObj(r.reference) ? r.reference : {},
      turn_paths: projectTurnPaths(r.turn_paths),
      llm: isObj(r.llm) ? r.llm : null,
      code_identity: typeof r.code?.identity === "string" ? r.code.identity : null,
      source: isObj(r.source) ? { adapter: String(r.source.adapter ?? ""), path: String(r.source.path ?? ""), sha256: String(r.source.sha256 ?? "") } : null,
    };
  });
  const reporters = (m.declaration.reporters ?? []).filter(isObj).map((x) => ({
    name: String(x.name), level: x.level === "agent" ? "agent" : "model", unit: x.unit ?? null,
    description: String(x.description ?? ""), cumulative: x.cumulative === true && x.level === "model" }));
  return {
    model: String(m.model), runs, reporters,
    configs: m.configs.map((c) => ({ config_index: c.config_index, config_id: String(c.config_id), params: isObj(c.params) ? c.params : {} })),
    warmup: Number.isInteger(m.declaration.warmup) ? m.declaration.warmup : null,
    portrayal: isObj(m.declaration.portrayal) ? m.declaration.portrayal : null,
    augmented: m.declaration.augmented === true,
    design: isObj(m.design) ? { steps: m.design.steps, every: m.design.every, kind: String(m.design.kind ?? ""),
      seeds: Array.isArray(m.design.seeds) ? m.design.seeds : [], max_wall_s: m.design.max_wall_s ?? null } : {},
    counts: isObj(m.counts) ? m.counts : {},
    commits: [...new Set(runs.map((r) => r.commit))],
    phase: typeof m.phase === "string" ? m.phase : null,
    release: isObj(m.release) ? { id: String(m.release.id ?? ""), publication: m.release.publication == null ? null : String(m.release.publication) } : null,
    checks: isObj(m.checks) ? m.checks : null,
    source: isObj(m.source) ? m.source : null,
    started: m.runs.map((r) => r.started).filter((v) => typeof v === "string").sort()[0] ?? null,
    hosts: [...new Set(runs.map((r) => r.host_id))],
  };
}

// baseagent-table/v1 -> {columns: [names], units, rows, level, point, every}.
export function projectTable(t, path) {
  need(isObj(t) && t.schema === "baseagent-table/v1", `${path}: not a baseagent-table/v1 file`);
  need((t.point === "after_step" || t.point === "end_of_period") && Array.isArray(t.columns) && Array.isArray(t.rows), `${path}: unexpected table layout`);
  return { level: t.level, point: t.point, every: t.every, time_unit: t.time_unit === "period" ? "period" : "tick", columns: t.columns.map((c) => String(c.name)),
    units: t.columns.map((c) => c.unit ?? null), rows: t.rows };
}

// baseagent-trace/v1 -> the fields the replay uses.
export function projectTrace(tr, what) {
  need(isObj(tr) && tr.schema === "baseagent-trace/v1", `${what}: not a baseagent-trace/v1 file`);
  const frames = Array.isArray(tr.frames) ? tr.frames.filter((f) => isObj(f) && Number.isInteger(f.t)) : [];
  const legend = {};
  if (isObj(tr.legend)) for (const [k, v] of Object.entries(tr.legend)) if (isObj(v)) legend[k] = { label: String(v.label), color: safeColor(v.color) };
  const series = {};
  if (isObj(tr.series)) for (const [k, v] of Object.entries(tr.series)) if (Array.isArray(v)) series[k] = v;
  return {
    model: String(tr.model), seed: Number.isInteger(tr.seed) ? tr.seed : null,
    grid: isObj(tr.grid) && Number.isInteger(tr.grid.width) && Number.isInteger(tr.grid.height) ? { width: tr.grid.width, height: tr.grid.height } : null,
    cell_kind: tr.cell_kind === "scalar" ? "scalar" : "categorical", legend,
    frames: frames.map((f) => ({ t: f.t, cells: Array.isArray(f.cells) ? f.cells : [], agents: Array.isArray(f.agents) ? f.agents : [],
      scalars: isObj(f.scalars) ? f.scalars : {} })),
    series, events: Array.isArray(tr.events) ? tr.events.filter((e) => isObj(e) && Number.isInteger(e.t)) : [],
  };
}

// A colour from a data file is used only if it is a hex colour or a numeric rgb()/hsl() (the forms the shipped
// legends use); anything else, such as url(...), would let a file make the page fetch from another site.
const COLOR = /^(?:#[0-9a-fA-F]{3,8}|(?:rgb|hsl)a?\([0-9.,%\s]+\))$/;
export function safeColor(c, fallback = "#888888") {
  return typeof c === "string" && COLOR.test(c.trim()) ? c.trim() : fallback;
}

// Labels for configurations naming only the parameters that vary between them; the fixed ones are returned apart.
export function configLabels(configs) {
  const keys = [...new Set(configs.flatMap((c) => Object.keys(c.params)))];
  const varying = keys.filter((k) => new Set(configs.map((c) => JSON.stringify(c.params[k]))).size > 1);
  const fixed = keys.filter((k) => !varying.includes(k)).map((k) => `${k} = ${configs[0].params[k]}`);
  // A family is named by its settings alone (UX-228; the garden's family tiles, report 07 S3), not by an index that
  // reads as #0 here and 1. elsewhere. Two settings that would read the same are told apart by their position.
  const base = (c) => varying.map((k) => `${k}=${c.params[k] ?? "(default)"}`).join(", ") || "the only setting";
  const seen = new Map(configs.map((c) => [base(c), 0]));
  for (const c of configs) seen.set(base(c), seen.get(base(c)) + 1);
  const labels = new Map(configs.map((c) => [c.config_id, seen.get(base(c)) > 1 ? `${base(c)} (setting ${c.config_index + 1})` : base(c)]));
  return { labels, fixed };
}

// The experiment's recorded name when a manifest comes from the results server (its experiment list has it);
// otherwise the manifest's folder name. Nothing is fetched that may not exist.
export async function experimentName(url) {
  const folder = url.split("/").slice(-2, -1)[0] || "experiment";
  const m = url.match(/(?:^|\/)api\/file\/([0-9a-f]+)\/(?:(.*)\/)?manifest\.json$/);
  if (!m) return { name: folder, root: null, rel: null };
  try {
    const r = await fetch(`../api/experiments?root=${m[1]}`, { cache: "no-store" });
    if (!r.ok) return { name: folder, root: m[1], rel: m[2] ?? "." };
    const e = (await r.json()).experiments.find((x) => x.rel === (m[2] ?? "."));
    return { name: typeof e?.name === "string" ? e.name : folder, root: m[1], rel: m[2] ?? "." };
  } catch {
    return { name: folder, root: m[1], rel: m[2] ?? "." };
  }
}

// Gunzip bytes in the browser (DecompressionStream; every current browser has it).
export async function gunzip(bytes) {
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

// Load a manifest from either source. When the manifest keeps its runs in a runs table (metaplan C2), the table is
// read EAGERLY, checked against its sha256 and size, and its records become the manifest's runs, so every page sees
// the same `runs` whether a batch has 16 runs or 44,000.
export async function openManifest(source, rel = "manifest.json") {
  const raw = parseJSON(await source.bytes(rel), rel);
  const t = isObj(raw) ? raw.runs_table : null;
  if (isObj(t) && (!Array.isArray(raw.runs) || raw.runs.length === 0)) {
    if (!SAFE_REL.test(t.path) || !HEX64.test(t.sha256)) throw new LoadError("the manifest's runs table entry is malformed");
    const gz = await source.bytes(t.path);
    if (gz.length !== t.bytes || (await sha256(gz)) !== t.sha256) throw new LoadError(`${t.path} differs from the sha256 the manifest records; it was not used`);
    const text = new TextDecoder("utf-8", { fatal: true }).decode(await gunzip(gz));
    raw.runs = text.split("\n").filter((l) => l.trim()).map((l, i) => {
      try { return JSON.parse(l); } catch { throw new LoadError(`${t.path}: line ${i + 1} is not JSON`); }
    });
    if (raw.runs.length !== t.rows) throw new LoadError(`${t.path} has ${raw.runs.length} rows; the manifest says ${t.rows}`);
  }
  return projectManifest(raw);
}

// One run's time table: its table file when it has one (checked against its sha256), else its inline periods
// (metaplan C1), else null. Pages use this instead of reading table files themselves.
export async function runTable(source, run) {
  const f = run.files.model_table_json;
  if (f) return projectTable(await readListed(source, f, run.run_id), f.path);
  if (run.periods) {
    return { level: "model", point: "end_of_period", every: 1, time_unit: "period", columns: ["t", ...run.periods.columns],
      units: [null, ...run.periods.columns.map(() => null)], rows: run.periods.rows.map((r, i) => [i + 1, ...r]) };
  }
  return null;
}
