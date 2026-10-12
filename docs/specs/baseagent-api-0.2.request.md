# Request: baseAgent 0.2 — a documented API for the double-auction pathway

- **Status:** DRAFT v1 for Jim's approval (2026-10-12). Integration plan item T1-9 (decision D15). When approved, plan
  item T2-8 implements it. **Not to be implemented before approval.**
- **Reopens:** the deferral in `docs/specs/baseagent-api.request.md` (v0.1-lite), which switched the full API off
  "until a concrete outside consumer and a new request". The consumers now exist (§1), and this is the new request.
- **Requested by:** Jim (operator). **Repository:** `baseAgent`, which stays private (v0.1-lite §3.8 still holds).
- **Written for:** an LLM coding agent that will build this on a branch, one pull request, and stop for review before
  merging (decision D19).

Read the whole request before starting. When this request and the code disagree, the code wins: report the
difference instead of guessing. Where it says "propose", record the proposal in the plan and in the final report
before implementing it.

## 1. Why now: the outside consumers

v0.1-lite deferred API promotion until a concrete outside consumer existed. On 2026-10-12 three appeared:

1. **The paper's pathway.** The AgenticCapital paper is meant to show other scholars how to run a study like
   Experiment 1 on baseAgent. The integration review (2026-10-12, gap G-02) found that everything such a study needs
   lies outside `STABILITY.md`'s public surface: `models/` and `experiments/` are not packaged, `augment.llm_choice`
   is not in `augment.__all__`, and `augment.backends` is "not covered".
2. **Experiment 1's own 0.2 driver.** Decision D21 moves Experiment 1 onto baseAgent 0.2, installed as a package
   (plan items T3-1 and T3-2), before its final runs. Its driver will import the market, the decision protocol and
   the production layer from the installed package.
3. **The language ports and the Wasm component.** Decisions D5 and D10 have five ports and one Wasm component
   implement the v15 market specification (plan item T1-6), and decision D8 has them call models through one shared
   gateway. Each needs a stable Python counterpart and a stable gateway protocol.

## 2. What to make public

Each surface below gets documentation, an entry in `STABILITY.md`, tests of its documented behaviour, and a
`CHANGELOG.md` entry. "Public" keeps v0.1-lite's meaning: 0.x, documented names only, no further SemVer commitment.

| # | Surface | Today | After |
|---|---|---|---|
| 1 | **The v15 double-auction market** (`models/cda`, after plan items T2-1 to T2-3): the model, order book, period rules, strategies (ZI-C, ZI-U, TAKE, ZIP, GD), information views and canonical event stream | `models/cda/`, unpackaged | a packaged module (location: **propose**, §3.2), documented against the v15 specification |
| 2 | **The decision protocol** (`augment.llm_choice`): `request_choice`, `request_value`, the strict parsers, and the no-substitution mode added by plan item T2-6 | in `augment/`, not in `__all__` | in `augment.__all__`, with both modes documented |
| 3 | **The sealed-backend recipe**: how to freeze a model profile, build a sealed backend from it and check the uniformity manifest | `augment.backends.*`, "not covered" | a documented recipe with a scripted backend for tests. The backends' internals stay "not covered"; only the recipe's entry points become public |
| 4 | **The production layer** (`experiments/agenticcapital_production`): the decider, `MediatedClient`, journal-before-call, the code identity and the preflights | under `experiments/`, unpackaged | a packaged module (location: **propose**), with endowment custody per plan item T2-5 |
| 5 | **The gateway client protocol**: the request and reply a port or Wasm host exchanges with the shared gateway | does not exist | a documented protocol and a Python client, placed as `@security`'s review (plan item T1-8) and Jim's choice decide |

The CLI, `run_model` and the model registry stay deferred: none of the three consumers needs them.

## 3. Hard constraints

1. **Experiment 1's 0.1 record is untouchable.** Never change `v0.1.0` (`281a8de`) or `release/0.1`, and never change a
   file in Experiment 1's pinned set on `release/0.1`. Read the pinned set from
   `experiments/agenticcapital_production/identity.py` (`HARNESS_FILES`, `HARNESS_DIRS`, `PRODUCTION_DIR`) at the
   start. On `main` (0.2) pinned files may change, under plan item T3-1's identity update.
2. **The PEP 420 hazard.** `models/` has no `__init__.py` on purpose: Experiment 1's 0.1 driver imports
   `models.zi_traders` from a nested clone as a namespace portion, and an installed regular `models` package would
   shadow it (`STABILITY.md`, "Not covered"). **Propose** where the market and the production layer live. Candidates
   are `baseagent.markets.cda` and `baseagent.production`, or a separate distribution; never a top-level `models`
   package. The proposal must include a test that a 0.1 nested-clone import still resolves to the clone.
3. **Behaviour does not change by being packaged.** Moving or re-exporting code must leave the replay oracle (plan
   item T0-3) at zero mismatches, and the rng vectors (`docs/specs/rng/`) passing.
4. **No credentials in the package.** The sealed-backend recipe reads keys only through the existing secrets
   providers. Tests use the scripted backend only. No test makes a network call.
5. **Privacy.** The distribution stays `Private :: Do Not Upload`. Add no publish workflow, index URL or upload
   credential.
6. **POLA.** Packaging grants no new authority. A plain agent still gets no `ModelAccess`. Every public constructor
   that grants model access takes the `CapabilityManager` explicitly; none reaches for a global.

## 4. Process

1. Branch from `main` after plan items T2-1 to T2-6 and T1-8 are merged (the plan's dependencies for T2-8).
2. Rule 9: write a plan and steps file in `tmp/by-week/<YYYY-Www>/` before the first change.
3. Measure the test baseline on `main` first and record the failing IDs. The three scikit-learn Sugarscape backend
   tests fail on 2026-10-12 when scikit-learn is absent.
4. One pull request. Stop before merge; Jim merges.

## 5. Gates (all must pass)

1. Root `pytest` fails exactly the baseline's IDs.
2. **New tests:**
   - each public surface's documented behaviour;
   - the PEP 420 guard (§3.2);
   - an offline wheel build that contains the new modules and no `serve` package.
3. **The replay oracle** reports zero mismatches against `main` before the change, and the rng vectors pass.
4. **The tutorial** (plan item T1-5) runs using only documented names. Add a test that greps its imports against
   `STABILITY.md`.
5. **Security:**
   - a `@security` verdict before the branch is pushed;
   - `python -m agentteams.scan` over the diff shows no high-severity findings;
   - a `@code-hygiene` audit before merge.

## 6. Deliverables

- [ ] The packaged modules and re-exports (§2), with the location proposal (§3.2) and its resolution.
- [ ] `STABILITY.md` and `CHANGELOG.md` entries; module documentation for each surface.
- [ ] Tests (§5).
- [ ] A final report of at most 500 words: the commits, every proposal and its resolution, the gate results with
  numbers, and follow-ups.

## 7. Out of scope

- The CLI, `run_model`, the model registry, and a per-module API reference with signature-parity tests.
- Building the gateway itself (plan item T4-9). §2 row 5 covers only its client protocol.
- The ports and the Wasm component (plan items T4-1 to T4-8).
- Any change on `release/0.1`.
- Publishing, or changing repository visibility.

## 8. Stop and report, instead of improvising, when

- packaging would change how Experiment 1's 0.1 driver imports the harness;
- a surface cannot be documented without promising behaviour the v15 specification leaves open;
- the oracle reports a mismatch that the change did not declare in advance;
- anything would make the repository or package public.

## 9. Revision log

- **v1 (2026-10-12):** drafted for plan item T1-9 after decisions D1 to D24. Awaiting Jim's approval.
- **Implemented (2026-10-12, plan item T2-8; approval is the merge).** The proposals and their resolution:
  - **Location (§3.2):** the market is `baseagent.markets` (`baseagent.markets.zi_traders`, `baseagent.markets.cda`) and
    the production layer is `baseagent.production`, inside the `baseagent` distribution; no top-level `models` package
    and no separate distribution. The pre-0.2 paths (`models.zi_traders`, `models.cda.*`,
    `experiments.agenticcapital_production.*`) stay in the checkout as aliases that resolve to the same module objects
    (`baseagent/_alias.py`); they are not in the wheel. `tests/test_api_02.py` checks that a 0.1 nested clone's
    `models.zi_traders` still resolves to the clone, both beside the checkout and beside the installed package alone.
  - **Identity:** `identity.PRODUCTION_DIR` follows the move (`baseagent/production`), and `HARNESS_FILES` also hashes
    the moved market, the alias shims and the alias mechanism. The moved files stay inside the repository.
  - **Gateway client (§2 row 5):** `docs/specs/gateway-client-protocol.md` and `augment.gateway_client`, tested against a
    fake in-process server only.
