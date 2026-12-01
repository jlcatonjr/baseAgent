# wasm/python/guest.py — the Python GUEST for `world augmented-agent` (Route-W, fourth spoke).
#
# This is a *generic confined actuator*: it contains NO model logic. The model runs in the HOST
# (`wasm/demo/model-hosts.mjs`), not in this guest; neither the Python reference models (`models/`) nor
# `baseagent/` are compiled in, and there is no `ports/python/`. (Corrected 2026-10-02; see
# LLMWorkflowReliabilityABM report #17.) Each `step()` runs one augmented agent over the FROZEN WIT surface
# (`wit/baseagent-abm.wit`, world `augmented-agent`), acquiring each capability through the
# host-minted accessor. It is byte-for-byte the same generic confined actuator as the Rust
# (`wasm/rust/src/lib.rs`) and C (`wasm/ccpp/src/guest.c`) spokes.
#
# ─────────────────────────────────────────────────────────────────────────────────────────────
# THE doc-08 §4.1 DUAL AXIS — TWO DISTINCT GUARANTEES, KEPT DISTINCT
# ─────────────────────────────────────────────────────────────────────────────────────────────
#  1. OWNERSHIP = STRUCTURAL POLA (proven by SOURCE REVIEW of *this* file).
#     The guest's entire authority is the world's IMPORTS. `componentize-py bindings` generates a
#     `wit_world` package whose `imports/` contains exactly `locale`, `rng`, `market`,
#     `model_access` — and NOTHING else. There is no symbol anywhere reachable from this module for
#     "the backend", "the grid", "the order book", or another trader's private value: the guest
#     cannot even *name* un-imported authority. "No ambient authority" is here a property of the
#     names the binding permits, fixed when the component is built.
#  2. THE WASM SANDBOX = RUNTIME ISOLATION (proven by the HARNESS on the operator's ARTIFACT).
#     Source review cannot prove the *binary* cannot escape — that is the wasm boundary's job, at
#     run time, on a real `.wasm`. The shared `wasm/harness/run-component.mjs` asserts, behaviourally,
#     that the backend is unreachable from the guest's imports and that `model.ask` stays mediated.
#     Because CPython is an EMBEDDED ENGINE that links the full WASI 0.2.x surface (sockets/filesystem
#     included), the harness detects that surface and feeds this guest real `preview2-shim` WASI
#     automatically (a main-ratified Phase-0 upgrade, 2026-09-06); light guests keep the no-op stub.
#     See BUILD.md §"Engine guests on the shared harness".
#
#  Do not conflate them: (1) is what you can read here; (2) is what the harness must still show.
#
# ─────────────────────────────────────────────────────────────────────────────────────────────
# BINDINGS (componentize-py) — see BUILD.md for the pinned version (audit F5: encoder/validator skew)
# ─────────────────────────────────────────────────────────────────────────────────────────────
# `componentize-py -d wit -w augmented-agent bindings <dir>` generates the `wit_world` package:
#   * `wit_world.WitWorld`               — Protocol with `step(self) -> bool` (the world export);
#                                          this module implements it as `class WitWorld(...)`.
#   * `wit_world.imports.locale`         — `get_view() -> View`; `View.{here, census, empty_cells,
#                                          resource_at, move_to}` + `Cell`.
#   * `wit_world.imports.rng`            — `get_stream() -> StreamHandle`; `.next()/.int_below()`.
#   * `wit_world.imports.market`         — `get_handle() -> Handle`; post/observe methods.
#   * `wit_world.imports.model_access`   — `get_model() -> Model`; `Model.ask(str) -> str` (raises
#                                          `Err(AskError)` on the result-err path); `AskError` variant.
# If any accessor or resource does not bind cleanly under the operator's pinned componentize-py,
# that is a CONTRACT-EXERCISER finding: report it to `main` (the Phase-0 owner) BEFORE diverging.
# Do NOT fork the WIT.
import wit_world
from wit_world.imports import locale, market, model_access
from wit_world.imports.locale import Cell


# "y N" benchmark cap. N comes from the untrusted reply, so every guest (C, C++, Rust, Endo.js, Python, Julia)
# runs at most Y_MAX_ITERS iterations: 50x the benchmark's W = 20,000 (wasm/bench/bench-compute.mjs), so the
# benchmark is unchanged. A liveness bound; tests/test_guest_y_cap.py checks that the guests agree.
Y_MAX_ITERS = 1_000_000


def _ints(s):
    """Pull the integer args out of the model's reply (untrusted DATA, C-4). Mirrors the Rust guest's
    split-on-non-digit parse: every maximal digit run becomes one int, in order."""
    out = []
    cur = ""
    for ch in s:
        if ch.isdigit():
            cur += ch
        elif cur:
            out.append(int(cur)); cur = ""
    if cur:
        out.append(int(cur))
    return out


class WitWorld(wit_world.WitWorld):
    """The world export is implemented on this class. It holds NO fields: an augmented agent's
    endowment is the world's imports, not any captured state — the strongest possible statement of
    'authority = imports, nothing ambient'."""

    def step(self) -> bool:
        """One activation of the generic CONFINED ACTUATOR (doc 01 §4): read own cell via the scoped
        locale, ask the mediated model for an ACTION, actuate the reply through capabilities ONLY.
        The intelligence lives in the model; the agent is the hands. Fail-closed: a refused/errored
        ask -> stay.

        Action protocol (identical across ports): "m X Y" move · "b P" post bid · "a P" post ask ·
        "y N" benchmark compute-sink · "d" die · else stay.
        """
        with locale.get_view() as view:              # scoped to THIS agent's cell — never the grid
            here = view.here()
            prompt = f"act {here.x} {here.y}"
            with model_access.get_model() as model:   # MEDIATED — the backend is NOT nameable here
                try:
                    ans = model.ask(prompt)
                except Exception:
                    return True                       # fail-closed: stay
            # The reply is untrusted DATA (C-4): parse the action + its integer args, bounded by capability.
            a = (ans.lstrip()[:1] or "s")
            nums = _ints(ans)
            if a == "m":
                if len(nums) >= 2:
                    view.move_to(Cell(nums[0], nums[1]))   # move ONLY within the endowed locale
                return True
            if a in ("b", "a"):
                if nums:
                    with market.get_handle() as mkt:       # attenuated: post only, never the book
                        (mkt.post_bid if a == "b" else mkt.post_ask)(float(nums[0]))
                return True
            if a == "y":
                # BENCHMARK action "y N": N iterations of a 32-bit integer-mix loop IN PYTHON, then
                # post the result as a bid — a non-elidable capability sink (wasm/bench/bench-compute.mjs).
                # Byte-for-byte the same 4 ops as the Rust/C/Endo.js guests, so the sweep's slope
                # isolates raw per-language compute (masking keeps every step within u32).
                n = min(nums[0], Y_MAX_ITERS) if nums else 0   # cap N at Y_MAX_ITERS (see its declaration)
                h = ((here.x * 73856093) ^ (here.y * 19349663) ^ 0x9E3779B9) & 0xFFFFFFFF
                for _ in range(n):
                    h ^= (h << 13) & 0xFFFFFFFF
                    h ^= h >> 17
                    h ^= (h << 5) & 0xFFFFFFFF
                    h = (h * 0x9E3779B1) & 0xFFFFFFFF
                with market.get_handle() as mkt:
                    mkt.post_bid(float(h % 1000))
                return True
            if a == "d":
                return False                          # died (e.g. Sugarscape starvation) — host reaps
            return True                               # "s" / unknown -> stay
