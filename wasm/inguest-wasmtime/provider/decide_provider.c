/* wasm/inguest-wasmtime/provider/decide_provider.c — a deterministic STUB provider of baseagent:model/decide
 * (wit-model/baseagent-model.wit), composed into each in-guest model component with `wasm-tools compose` so the
 * model runs on the wasmtime CLI (report #17 §11.3 gap 2, option A of wasm/inguest-wasmtime-feasibility.md).
 *
 * Reader: whoever maintains wasm/scripts/build-inguest-wasmtime.sh or experiments/battery/compare_inguest_wasmtime.mjs.
 *
 * One provider binary per policy, chosen at compile time (-DBA_STUB_POLICY=0|1|2). The policy cannot be chosen at
 * run time: the composed component's only input is run(args), which goes to the model, and the pinned wasmtime
 * grant passes no environment (never --env).
 *   0 empty    every ask -> -1 (the guest uses its rule; the same END as the --no-ask parity run)
 *   1 last     every ask -> n-1 (zi: n = hi-lo+1, so the price is hi)
 *   2 reqhash  every ask -> FNV-1a-64(canonical request bytes) mod n
 * The canonical request bytes are the native ASK line the host would rebuild from the typed request
 * (experiments/battery/native_augmented_host.mjs rebuildAskLine; ports/c/core/ba_augmented.h prints the same bytes):
 *   ctx      "ASK <n> <v0 %.4f> ... [ rule <k>]"     sugdesc/dgadesc  "ASK <n> <tag> <f0 %d> ... [ rule <k>]"
 *   zi       "ASK <n> zi <buyer|seller> <lo> <hi> <bid> <ask> <ceiling>"
 * so the native leg can apply the identical function to the line the native binary prints. This is NOT the host's
 * `hash` stub (sha256 of the host-rendered PROMPT): prompts are host templates and are not rebuilt here.
 *
 * What this provider is not: it has no mint cap, budget, revocation, per-agent accounting, prompt, parser or
 * accuracy scorer. Those are host policy (Layer 5) in experiments/battery/inguest_cell.mjs and are not reproduced.
 * get-decider always succeeds; ask is total (always returns an s32).
 *
 * Enforcement (W1): the provider's world imports nothing, so composing it adds no import to the model component
 * (Layer 1; the build records `wasm-tools component wit` of the provider and of every composed component).
 */
#include "decide_provider.h"
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#ifndef BA_STUB_POLICY
#error "define BA_STUB_POLICY (0 empty, 1 last, 2 reqhash)"
#endif

struct exports_baseagent_model_decide_decider_t { uint32_t agent; };

typedef exports_baseagent_model_decide_request_t request_t;

/* FNV-1a 64 (offset basis 0xcbf29ce484222325, prime 0x100000001b3) over a byte stream. */
static uint64_t fnv(uint64_t h, const char *s, size_t len) {
  for (size_t i = 0; i < len; i++) { h ^= (unsigned char)s[i]; h *= 0x100000001b3ULL; }
  return h;
}
static uint64_t fnv_str(uint64_t h, const char *s) { return fnv(h, s, strlen(s)); }

/* Formatting WITHOUT stdio: printf would link wasi-libc's FILE machinery and with it fd_write/fd_seek/fd_close
 * imports, i.e. WASI authority the provider does not need. These two produce the same bytes as %d and %.4f for
 * the values the guests send. */
static uint64_t fnv_int(uint64_t h, int64_t v) {          /* %d / %u */
  char buf[24]; int i = (int)sizeof buf;
  uint64_t u = v < 0 ? (uint64_t)0 - (uint64_t)v : (uint64_t)v;
  do { buf[--i] = (char)('0' + u % 10); u /= 10; } while (u);
  if (v < 0) buf[--i] = '-';
  return fnv(h, buf + i, sizeof buf - (size_t)i);
}
/* %.4f for a ctx value. The guests send each value as the double nearest its own %.4f text t = k/10^4
 * (decider_transport.c; the host rejects any other value, rebuildAskLine "ctx-unrounded"), and |x| < 1e9.
 * For such x, round(|x| * 10^4) == |k| exactly (the product's error is far below 0.5), so printing k as
 * <k / 10^4>.<k % 10^4, 4 digits> reproduces t, which is also C's correctly rounded %.4f of x. A negative zero
 * prints "-0.0000", as C does. Values outside that contract are not produced by any guest; they hash to a
 * fixed token so the function stays total. */
static uint64_t fnv_f4(uint64_t h, double x) {
  if (!(x == x) || x >= 1e9 || x <= -1e9) return fnv_str(h, "?");
  int neg = __builtin_signbit(x) != 0;
  double a = neg ? -x : x;
  uint64_t k = (uint64_t)__builtin_round(a * 10000.0);
  char frac[5] = { (char)('0' + (k / 1000) % 10), (char)('0' + (k / 100) % 10), (char)('0' + (k / 10) % 10),
                   (char)('0' + k % 10), 0 };
  if (neg) h = fnv_str(h, "-");
  h = fnv_int(h, (int64_t)(k / 10000));
  h = fnv_str(h, ".");
  return fnv_str(h, frac);
}

/* Hash the canonical native ASK line for (n, req, rule) without materialising it. */
static uint64_t request_hash(uint32_t n, const request_t *req, const uint32_t *rule) {
  uint64_t h = 0xcbf29ce484222325ULL;
  h = fnv_int(fnv_str(h, "ASK "), n);
  switch (req->tag) {
    case EXPORTS_BASEAGENT_MODEL_DECIDE_REQUEST_CTX:
      for (size_t i = 0; i < req->val.ctx.len; i++) h = fnv_f4(fnv_str(h, " "), req->val.ctx.ptr[i]);
      break;
    case EXPORTS_BASEAGENT_MODEL_DECIDE_REQUEST_SUGDESC:
    case EXPORTS_BASEAGENT_MODEL_DECIDE_REQUEST_DGADESC: {
      int sug = req->tag == EXPORTS_BASEAGENT_MODEL_DECIDE_REQUEST_SUGDESC;
      const decide_provider_list_f64_t *f = sug ? &req->val.sugdesc : &req->val.dgadesc;
      h = fnv_str(h, sug ? " sugdesc" : " dgadesc");
      for (size_t i = 0; i < f->len; i++) h = fnv_int(fnv_str(h, " "), (int64_t)f->ptr[i]);
      break;
    }
    case EXPORTS_BASEAGENT_MODEL_DECIDE_REQUEST_ZI: {
      const exports_baseagent_model_decide_zi_quote_t *q = &req->val.zi;
      h = fnv_str(h, q->role == EXPORTS_BASEAGENT_MODEL_DECIDE_ROLE_BUYER ? " zi buyer" : " zi seller");
      const int32_t v[5] = { q->lo, q->hi, q->bid, q->ask, q->ceiling };
      for (int i = 0; i < 5; i++) h = fnv_int(fnv_str(h, " "), v[i]);
      return h;                                  /* the native zi line carries no rule suffix */
    }
    default: break;
  }
  if (rule) h = fnv_int(fnv_str(h, " rule "), *rule);
  return h;
}

int32_t exports_baseagent_model_decide_method_decider_ask(exports_baseagent_model_decide_borrow_decider_t self,
    uint32_t n, exports_baseagent_model_decide_request_t *req, uint32_t *maybe_rule) {
  (void)self;
  int32_t idx = -1;
  (void)maybe_rule;
#if BA_STUB_POLICY == 1
  if (n >= 1) idx = (int32_t)(n - 1);
#elif BA_STUB_POLICY == 2
  if (n >= 1) idx = (int32_t)(request_hash(n, req, maybe_rule) % (uint64_t)n);
#endif
  (void)request_hash;
  exports_baseagent_model_decide_request_free(req);   /* the export owns the lifted list */
  return idx;
}

bool exports_baseagent_model_decide_get_decider(uint32_t agent, exports_baseagent_model_decide_own_decider_t *ret,
    exports_baseagent_model_decide_error_t *err) {
  struct exports_baseagent_model_decide_decider_t *rep = malloc(sizeof *rep);
  if (!rep) { *err = EXPORTS_BASEAGENT_MODEL_DECIDE_ERROR_HANDLE_CAP; return false; }
  rep->agent = agent;
  *ret = exports_baseagent_model_decide_decider_new(rep);
  return true;
}

void exports_baseagent_model_decide_decider_destructor(exports_baseagent_model_decide_decider_t *rep) { free(rep); }
