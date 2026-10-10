// experiments/battery/key_info.mjs — the one OpenRouter key-info GET (/api/v1/key) of the battery's spend tools, shared
// by reconcile_spend.mjs (usage_daily) and usage_watchdog.mjs (usage) so the key handling cannot drift between them.
//
// Reader: @security. The key is read from .env by openrouter_backend.mjs readOpenRouterKey() (unless the caller passes
// one, e.g. a test hook), handed to curl only in a `--config -` header on stdin (never argv, never logged), with `-q`
// first (no ~/.curlrc) and https only (--proto =https --proto-redir =https), as openrouter_backend.mjs's chat calls do.
// The caller parses the body; this module returns it and drops its key reference.
import { spawnSync } from "node:child_process";

export const KEY_INFO_URL = "https://openrouter.ai/api/v1/key";

// getKeyInfo({ key }) -> { ok: true, body } | { ok: false, why }. Never throws; never logs the key.
export async function getKeyInfo({ key = null } = {}) {
  let k = key;
  if (k === null) {
    try { k = (await import("./openrouter_backend.mjs")).readOpenRouterKey(); }
    catch (e) { return { ok: false, why: String((e && e.message) || e) }; }
  }
  const r = spawnSync("curl", ["-q", "-sS", "--proto", "=https", "--proto-redir", "=https", "-m", "30", KEY_INFO_URL, "--config", "-"],
    { input: `header = "Authorization: Bearer ${k}"\n`, encoding: "utf8", maxBuffer: 1024 * 1024 });
  k = null;
  if (r.error || r.status !== 0) return { ok: false, why: `curl ${r.error ? r.error.message : `exit ${r.status}`}: ${(r.stderr || "").slice(0, 120)}` };
  return { ok: true, body: r.stdout };
}
