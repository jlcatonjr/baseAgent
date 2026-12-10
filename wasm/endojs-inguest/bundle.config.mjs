// wasm/endojs-inguest/bundle.config.mjs — Rolldown configuration merged into `jco componentize --bundle`
// (--bundle-config). Repo-relative: every path is resolved from this file. Mode from INGUEST_MODE=js|endojs.
//
// 1. external: the WIT import `baseagent:model/decide@0.1.0` stays an import for componentize to wire.
// 2. seam swap: ports/endojs/core/augmented.mjs (node:fs + process.stdout) -> ./seam.mjs (decide transport).
// 3. agent id: in every bundled module that imports ports/endojs/core/augmented.mjs (matched by RESOLVED path) as
//    a namespace `X`, each call `X.pickY(` becomes `X.forAgent(this).pickY(` — `this` is the stepping Agent (its
//    .aid is the stable id). Found by an AST walk (Rolldown's this.parse, oxc), so comments and string text are
//    never counted. The number of rewrites per module is pinned in REWRITES (repo-relative path); any other count,
//    an unlisted importing module, a non-namespace import of the seam, or any other use of `X` fails the build
//    (a moved or new call site must be reviewed).
// 4. virtual:inguest-mode -> ./mode-js.mjs | ./mode-ses.mjs; `ses` -> wasm/endojs/node_modules/ses (pinned 1.15.0,
//    lockfile wasm/endojs/package-lock.json; installed by build-endojs.sh, never here).
// ports/endojs is read, never written.
import { resolve, dirname, relative, isAbsolute } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const MODE = process.env.INGUEST_MODE || "js";
if (MODE !== "js" && MODE !== "endojs") throw new Error(`INGUEST_MODE must be js|endojs, got '${MODE}'`);
const SEAM = resolve(HERE, "seam.mjs");
const MODE_FILE = resolve(HERE, MODE === "endojs" ? "mode-ses.mjs" : "mode-js.mjs");
const SES = resolve(ROOT, "wasm/endojs/node_modules/ses/index.js");
const CORE_AUGMENTED = resolve(ROOT, "ports/endojs/core/augmented.mjs");
const REWRITES = { "ports/endojs/models/schelling.mjs": 1, "ports/endojs/models/sugarscape.mjs": 1,
  "ports/endojs/models/zi_traders.mjs": 2 };
const PICKS = new Set(["pick", "pickCtx", "pickRange", "pickZi", "pickDesc"]);
const isRel = (id) => id.startsWith("./") || id.startsWith("../");
const fail = (m) => { throw new Error(`endojs-inguest: ${m}`); };

// Generic ESTree walk, parent first (oxc nodes carry start/end offsets into the source).
function walk(node, parent, visit) {
  visit(node, parent);
  for (const k of Object.keys(node)) {
    const v = node[k];
    if (Array.isArray(v)) { for (const c of v) if (c && typeof c.type === "string") walk(c, node, visit); }
    else if (v && typeof v === "object" && typeof v.type === "string") walk(v, node, visit);
  }
}

// The seam's namespace bindings in a module, by RESOLVED import path; throws on any import form not reviewed.
function seamNamespaces(ast, id) {
  const ns = new Set();
  for (const st of ast.body) {
    if (!/^(Import|ExportNamed|ExportAll)Declaration$/.test(st.type)) continue;
    const src = st.source && st.source.value;
    if (typeof src !== "string" || resolveSeam(src, id) !== CORE_AUGMENTED) continue;
    const specs = st.type === "ImportDeclaration" ? st.specifiers : null;
    if (!specs || specs.length !== 1 || specs[0].type !== "ImportNamespaceSpecifier") {
      fail(`${relative(ROOT, id)}: unreviewed import form of ports/endojs/core/augmented.mjs (only \`import * as X\`)`);
    }
    ns.add(specs[0].local.name);
  }
  return ns;
}
const resolveSeam = (src, importer) => (isAbsolute(src) ? src : (importer && isRel(src) ? resolve(dirname(importer), src) : null));

// Offsets just after `X` in each `X.pickY(` call (callee position only); any other reference to `X` fails the build.
function seamCallEdits(ast, ns, id) {
  const edits = [];
  walk(ast, null, (node, parent) => {
    if (node.type === "CallExpression") node.callee.__isCallee = true;
    if (node.type !== "Identifier" || !ns.has(node.name)) return;
    if (parent && parent.type === "ImportNamespaceSpecifier") return;
    const ok = parent && parent.type === "MemberExpression" && parent.object === node && !parent.computed
      && parent.__isCallee && parent.property.type === "Identifier" && PICKS.has(parent.property.name);
    if (!ok) fail(`${relative(ROOT, id)}: unreviewed use of the seam namespace '${node.name}' at offset ${node.start}`);
    edits.push(node.end);
  });
  return edits;
}

export default {
  external: [/^baseagent:/],
  resolve: { alias: { ses: SES } },
  plugins: [{
    name: "baseagent-endojs-inguest",
    resolveId(id, importer) {
      if (id === "virtual:inguest-mode") return MODE_FILE;
      if (resolveSeam(id, importer) === CORE_AUGMENTED) return SEAM;   // by resolved path, never by file name
      return null;
    },
    transform(code, id) {
      if (id.includes("/node_modules/") || id === SEAM) return null;
      const rel = relative(ROOT, id);
      const want = REWRITES[rel];
      if (typeof this.parse !== "function") fail("bundler has no this.parse (the AST walk is required; no text match)");
      const ast = this.parse(code);
      const ns = seamNamespaces(ast, id);
      if (!ns.size) {
        if (want !== undefined) fail(`${rel} no longer imports ports/endojs/core/augmented.mjs (expected ${want} call site(s))`);
        return null;
      }
      const edits = seamCallEdits(ast, ns, id);
      if (want === undefined) fail(`unreviewed module importing the seam: ${rel} (${edits.length} call site(s))`);
      if (edits.length !== want) fail(`${rel} has ${edits.length} seam call site(s), expected ${want}`);
      let out = code;
      for (const at of [...edits].sort((x, y) => y - x)) out = out.slice(0, at) + ".forAgent(this)" + out.slice(at);
      return { code: out, map: null };
    },
  }],
};
