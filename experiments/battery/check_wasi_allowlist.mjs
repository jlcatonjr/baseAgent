// experiments/battery/check_wasi_allowlist.mjs — P0-WASI-ALLOWLIST check for wasm32-wasip1 COMMAND modules.
//
//   node experiments/battery/check_wasi_allowlist.mjs [--lang c|cpp|rust]... [--allowlist <json>] [--print]
//        [<module.wasm> --as <lang>]
//
// Reader: the operator and the agents certifying the command-module legs.
//
// Reads each module's import section directly from the binary (no wasm-tools dependency; the parser below
// follows the core-module binary format, WebAssembly Core Specification §5.5.5 "Import Section"; citation to
// be registered via @reference-manager) and FAILS if the module imports anything — any module namespace, any
// field, any non-function kind — outside its language's pinned list in wasm/allowlists/cmd-wasip1.json.
// Default: every *.wasm in wasm/wasm-artifacts/cmd/<lang>/ for c, cpp and rust. --print lists the actual
// imports. A module importing FEWER items than its list passes (subset check) and the slack is reported.
//
// What a PASS means: the binary's declared import surface is a subset of the pinned list (no new WASI
// function, no sockets, no non-WASI host module appeared since the list was pinned). What it does NOT
// mean: that the listed imports are harmless. Every list includes path_open and fd_* (and environ_* for
// cpp/rust, random_get for rust); their denial comes from the runtime GRANT (no preopens, empty env,
// no network — Layer 5 enforced by wasmtime, Layer 3), not from the import surface (not Layer 1).
//
// Exit: 0 all within list; 1 any import outside a list; 2 usage / unreadable module / unknown language.
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { resolve, dirname, relative, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
export const DEFAULT_ALLOWLIST = resolve(ROOT, "wasm/allowlists/cmd-wasip1.json");
const KIND = ["func", "table", "memory", "global", "tag"];

function leb(buf, pos) {
  let result = 0, shift = 0, b;
  do { b = buf[pos++]; result += (b & 0x7f) * 2 ** shift; shift += 7; } while (b & 0x80);
  return [result, pos];
}
function name(buf, pos) { const [len, p] = leb(buf, pos); return [buf.subarray(p, p + len).toString("utf8"), p + len]; }

// Returns [{ module, field, kind }] from the import section (id 2) of a core module.
export function readImports(path) {
  const buf = readFileSync(path);
  if (buf.length < 8 || buf.readUInt32LE(0) !== 0x6d736100) throw new Error(`${path}: not a wasm binary`);
  if (buf.readUInt32LE(4) !== 1) throw new Error(`${path}: not a core module (version/layer ${buf.readUInt32LE(4).toString(16)}; components are out of scope here)`);
  let pos = 8;
  const out = [];
  while (pos < buf.length) {
    const id = buf[pos++];
    let size; [size, pos] = leb(buf, pos);
    const end = pos + size;
    if (id === 2) {
      let count, p = pos; [count, p] = leb(buf, p);
      for (let i = 0; i < count; i++) {
        let mod, field; [mod, p] = name(buf, p); [field, p] = name(buf, p);
        const kind = buf[p++];
        // skip the import descriptor
        if (kind === 0) { [, p] = leb(buf, p); }                                  // typeidx
        else if (kind === 1) { p++; const fl = buf[p++]; [, p] = leb(buf, p); if (fl & 1) [, p] = leb(buf, p); } // reftype + limits
        else if (kind === 2) { const fl = buf[p++]; [, p] = leb(buf, p); if (fl & 1) [, p] = leb(buf, p); }      // limits
        else if (kind === 3) { p += 2; }                                          // valtype + mut (MVP valtypes)
        else if (kind === 4) { p++; [, p] = leb(buf, p); }                        // tag: attr + typeidx
        else throw new Error(`${path}: unknown import kind ${kind}`);
        out.push({ module: mod, field, kind: KIND[kind] || String(kind) });
      }
      return out;
    }
    pos = end;
  }
  return out;
}

const key = (i) => (i.kind === "func" ? `${i.module}::${i.field}` : `${i.module}::${i.field}#${i.kind}`);

export function checkModule(path, lang, allow) {
  const list = allow.languages[lang];
  if (!list) return { path, lang, ok: false, error: `no allow-list for language ${lang}` };
  const allowed = new Set(list.imports);
  const actual = readImports(path).map(key);
  const outside = actual.filter((k) => !allowed.has(k));
  const unused = list.imports.filter((k) => !actual.includes(k));
  return { path, lang, ok: outside.length === 0, actual, outside, unused };
}

export function loadAllowlist(p = DEFAULT_ALLOWLIST) { return JSON.parse(readFileSync(p, "utf8")); }

function main() {
  const argv = process.argv.slice(2);
  const flag = (k) => { const i = argv.indexOf("--" + k); return i > -1 ? argv[i + 1] : undefined; };
  const allowPath = resolve(ROOT, flag("allowlist") || DEFAULT_ALLOWLIST);
  const print = argv.includes("--print");
  let allow;
  try { allow = loadAllowlist(allowPath); } catch (e) { console.error(`cannot read allow-list: ${e.message}`); process.exit(2); }
  const targets = [];
  const asLang = flag("as");
  const explicit = argv.filter((a, i) => a.endsWith(".wasm") && argv[i - 1] !== "--allowlist");
  if (explicit.length) {
    if (!asLang) { console.error("explicit module paths need --as <lang>"); process.exit(2); }
    for (const m of explicit) targets.push({ path: resolve(process.cwd(), m), lang: asLang });
  } else {
    const langs = argv.flatMap((a, i) => (argv[i - 1] === "--lang" ? a.split(",") : []));
    for (const lang of langs.length ? langs : Object.keys(allow.languages)) {
      const dir = resolve(ROOT, "wasm/wasm-artifacts/cmd", lang);
      if (!existsSync(dir)) { console.error(`missing ${relative(ROOT, dir)}`); process.exit(2); }
      for (const f of readdirSync(dir).filter((f) => f.endsWith(".wasm")).sort()) targets.push({ path: join(dir, f), lang });
    }
  }
  let bad = 0, err = 0;
  for (const t of targets) {
    let r;
    try { r = checkModule(t.path, t.lang, allow); } catch (e) { console.error(`ERROR ${relative(ROOT, t.path)}: ${e.message}`); err++; continue; }
    if (r.error) { console.error(`ERROR ${relative(ROOT, t.path)}: ${r.error}`); err++; continue; }
    if (!r.ok) bad++;
    console.log(`${r.ok ? "PASS" : "FAIL"}  ${t.lang.padEnd(4)} ${relative(ROOT, t.path)}  imports=${r.actual.length}`
      + (r.outside.length ? `  OUTSIDE: ${r.outside.join(" ")}` : "") + (r.unused.length ? `  (listed, not imported: ${r.unused.length})` : ""));
    if (print) for (const k of r.actual) console.log(`      ${k}`);
  }
  process.exit(err ? 2 : bad ? 1 : 0);
}

if (import.meta.url === `file://${process.argv[1]}`) main();
