# Remediation: prove the card reads from the right ABM file, and the agent reads from the card

*16 November 2026. Status: done (three audit rounds closed); v2 was revised after @adversarial's audit (section "Changes after audit"). Follows the path review of the same day.*

## The two links, and what currently guarantees them

| Link | What should hold | What holds today | Gap |
|---|---|---|---|
| **L1: ABM file to card** | The card's code is the code the plain (non-agent) agent runs, read from the module that defines it, and it is not stale | `Source(fn)` holds the function object, and `inspect.getsource` reads its file at render time; goldens catch edits; a test searches `step`'s source text for the function name | (a) `cda.zi` always shows `ZIC.quote`, whatever the trader's strategy class is (latent wrong card). (b) Nothing proves at runtime that the plain agent *calls* that code object; the name search is textual. (c) `inspect.getsource` reads through `linecache`, so a file edited after import can yield text that differs from the running code (a stale card). (d) Nothing proves the extracted text differs from the source only by the declared transformations |
| **L2: card to agent** | The text the LLM receives is the card; the agent acts on the value classified from that card; the card's inputs are what the plain rule receives in the same state | Code paths do this (`ask_card` → `decide` → `ModelAccess`), and the obedient-model parity tests imply it | (e) No test checks that the prompt bytes the backend received hash to the recorded `card_sha256`. (f) No test checks decision by decision that the card's inputs equal the arguments the plain rule received in the paired run. (g) The card does not keep its inputs, so a record cannot show them |

## Remediation

1. **Resolve the script at render time from the agent** (L1a). `Source` gains an optional `resolve(agent)` that returns the
   function the agent's own plain path calls (for `cda.zi`: `type(trader.strategy).quote`). The declared `fn` is used
   only when the agent has no such attribute (fixtures). The manifest records the resolved qualname. A test gives a
   strategy its own `quote` override and checks that the card shows the override.
2. **Code-match check at render** (L1c). Before extracting, the harness compiles the source text it read and checks
   that its bytecode equals the running function's (`co_code`, recursively over nested code objects). On a mismatch it
   first refreshes `linecache` and retries; if it still differs, the card is refused (`StaleSourceError`). The check is
   cached on the code object and the file's modification time and size, so it costs one compile per function per
   process.
3. **Transformation-only check** (L1d). After extraction, the harness reverses the declared renames on the card text
   and checks that its AST equals the original source's AST with docstrings removed. So the card differs from the
   source by exactly T1 and the declared T3, and by nothing else.
4. **Manifest provenance** (L1). Each source records its module, qualname, file (relative to the repository), first
   and last line, and the SHA-256 of both the raw source and the card text.
5. **Runtime call binding** (L1b, L2f). A verifier, `augment.script.verify`, does two things:
   - it traces, with `sys.setprofile`, every call of the seam's script code object during a plain run, and records
     the call arguments;
   - it runs the paired script-mode run with the obedient model, the tools on and live draws, and records each card's
     inputs.

   Tests then check, for every seam:
   - the plain agent calls the card's code object, from the file the manifest names;
   - the decisions pair one to one;
   - each card's inputs equal the plain call's arguments, by a per-seam projection.
6. **Prompt identity** (L2e). A recording backend checks that every prompt it receives hashes to a `card_sha256`
   recorded on an agent. It also checks that the number of prompts equals the number of decisions.
7. **The card keeps its inputs** (L2g). `Card.inputs` and `ScriptChoice.inputs` hold the (name, value) pairs shown.
8. **Regenerate and verify everything:**
   - goldens (`check --write`), and the seam page (`docs`);
   - the API site and the DAG check;
   - the smoke matrix (every seam, every language), and the full suite.
9. **Iterate.** `@harness-architect` re-audits all seams and `@adversarial` the assurance argument, until no finding
   is open.

## Acceptance

- For each of the five seams: L1 (a–d) and L2 (e–g) are each enforced by code or by a test that fails when broken.
- Mutation checks: each check is shown to fail on a deliberate break, then the break is reverted:
  - a strategy override is not shown on the card;
  - the source changes on disk after import;
  - an extra transformation is applied;
  - the prompt is tampered with;
  - the inputs are mapped wrongly.
- Every regenerated artifact is current. The full suite passes, apart from the known CI-skipped lane guard.

## Changes after audit (v2): these replace steps 1, 2, 3, 5 and 6, and add step 10

- **Step 2 becomes "one read, one source of truth".** The card's text no longer comes from `inspect.getsource`, which
  reads through `linecache`. Instead the harness:
  1. reads the module file's bytes once;
  2. parses the module and finds the function's node by qualname;
  3. compiles the whole module from those same bytes (`dont_inherit=True`, the running `optimize` level) and finds the
     code object by `co_qualname`;
  4. requires it to equal the running function's code object, compared recursively over `co_code`, the non-code
     constants, `co_names`, `co_varnames`, `co_freevars`, `co_cellvars`, the argument counts and `co_flags`, and
     ignoring line and position tables;
  5. takes the card text from that node.

  A mismatch refuses the card (`StaleSourceError`). Compiling the whole module avoids the method-at-top-level
  problems: `super()`, name mangling, closures and docstring indentation. Not covered: `__defaults__` and rebound
  globals, which are recorded as residual. The check was verified feasible on 3.11, 3.12 and 3.13 for all seven
  functions, including after warm-up.
- **Step 1 becomes "check, don't resolve".** `Source` gains `bound(agent)`, which returns the function the agent's plain
  path will call. If that is not the declared function (`is not`), the card is refused (`BindingError`). The template
  hash stays independent of the agent. The test swaps a constructed trader's strategy for a subclass with its own
  `quote`. (`ScriptCDATrader` refuses such a strategy at construction, so the swap is the only way to build the
  case.)
- **Step 3 becomes a round-trip check.** Each rename's target must occur exactly once in the card. The renames are then
  reversed, and the `ast.dump(include_attributes=False)` of the reversed card must equal that of the docstring-stripped
  source node.
- **Step 5 projects at capture, with roles.** Each `Source` has a role: `"called"` (the decision function, called
  with the card's inputs) or `"shown"` (its result is precomputed and passed in, as for Axtell's `tied_alternatives`).
  The tracer filters on `frame.f_code is target` and applies a per-seam projection at the `call` event; this avoids
  deep-copying 3.13's live `f_locals`. It pairs decisions by (agent id, ordinal), and also covers plain runs with
  `uses_harness`. For Axtell, it pairs the `tied_alternatives` and `choose_among` calls within one activation, and
  maps each candidate to its index.
- **Step 6 hashes at the backend boundary.** A wrapping backend records every `answer` and `answer_with_tools` call
  (prompt, tool specs, sampling). Each prompt must equal a recorded card's text, and the tool specs must equal that
  card's. The decision count must match.
- **Step 10 (new): one input path for both agents.** The LLM agents computed the card's inputs in their own copies of
  the plain step. ZI, Schelling and Axtell now compute the inputs in one method that both the plain and the LLM path
  call. Sugarscape (`_choose`) and CDA (`decide`) already share theirs. The tracer checks this in every mode.
- **The obedient test model is less circular.** Its parsing of the inputs is checked against `Card.inputs`
  (`literal_eval` equality) on every decision.

## Outcome (three audit rounds)

| Round | Reviewer | Findings | Closed by |
|---|---|---|---|
| Plan | @adversarial | The `co_code`-only comparison is too weak; the resolve step breaks the template hash; the round-trip is tautological; tool mode needs two requests; Axtell's projection; the input paths are duplicated | Plan v2 (above) |
| 1 | @adversarial | Binding was checked for cda.zi only; `int()` rounding; `_shape` gaps; coverage | Rule class attributes (`QUOTE_RULE`, `RELOCATION_RULE`, `MOVE_RULE`, `TIE_RULE`, `TIE_SET`) called by the plain steps and bound by every source and payoff; `exact_int`; `co_exceptiontable` and `repr` constants; self-containment (no defaults, closures or non-builtin globals); a ZI-U case, the Sugarscape harness case, seeds 5/11/23, the `_settle` trace |
| 1 | @harness-architect | Bypass through `llm_agent_cls` (the `AskSugarAgent` pattern); the hand-written `zi.quote` legal set; payoff binding; casts; duplicated prose inputs | `SCRIPT_ENTRY` and `check_entry` (at configuration and at every decision); `draw_range`; payoff `bound`; the prose paths use the shared input methods |
| 2 | @adversarial | A subclass could shrink `SCRIPT_ENTRY`; input and mode methods were unprotected; look-alike callables; None skipped binding; shadowed builtins | `SCRIPT_ENTRY` is a union over the MRO, owned by the base-most class; it lists the steps, input methods and `prompt_style`; strict `inspect.isfunction` identity; the `SCRIPT_FIXTURE` sentinel; shadowed builtins refused |
| 3 | Combined final | The claim holds for every seam. Information treatments could be silently dropped in cda.zi script mode; the prompt check ignored order | Refused in script mode; ordered pairing. Residuals documented in `docs/specs/script-card.spec.md` §11 |

Regenerated and verified:
- every seam's goldens (unchanged throughout: the card text never moved), the seam reference page, the API site and
  the DAG evidence;
- the strict docs build;
- the full suite;
- the script suites on Python 3.11 (CI's hash-locked environment), 3.12 and 3.13;
- the cda.zi language matrix (Python reference, C, C++, Rust, Wasm, Julia and Endo.js).
