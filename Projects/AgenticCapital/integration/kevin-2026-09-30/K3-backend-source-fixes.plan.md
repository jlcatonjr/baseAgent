# K3: Close Kevin's four boundary findings at the source (`openrouter.py`)

- **Parent:** `00-metaplan.md` · **Branch:** `ac-k-harness` (first commits) · **Status:** REVISED v2 (after
  `@adversarial`, `@conflict-auditor`, `@technical-validator` and `@security` reviews, 2026-09-30); all four
  fixes done (commit `88122d3`; code done, merge-ready audits: code-hygiene PASS-with-findings, `@adversarial`/`@conflict-auditor` merge reviews pending)
- **Source:** Kevin's letter L7 (red-team rounds 6–7). Kevin has closed each finding at their own boundary;
  closing them here makes the harness safe for any caller.

## 1. Findings, verified in the code (2026-09-30)

| # | Finding (Kevin) | Code | Fix |
|---|---|---|---|
| F1 | `endpoint_prices` reads an absent price as 0 and accepts a negative or non-finite price | `openrouter.py:110–113`: `float(p.get("prompt", 0)) * 1e6` | Raise `ProfileMismatch` if `prompt` or `completion` is absent. Parse **every** tariff component present in `pricing` strictly, as a finite number ≥ 0 (reject `bool`, `"nan"`, `"inf"` and non-numeric strings). Return prompt and completion as today, and add `endpoint_tariff()`, which returns the full validated map. |
| F2 | The parsers drop a present but invalid usage field silently (e.g. `prompt_tokens: 1.5`, a string `cost`) | `_put(meta, k, None)` at :358, :360, :362, :440, :442. Also, a NaN, infinite or negative float `cost` **passes** `_is_number` (:117) and is **stored** (:362, :442) | An absent field stays omitted, as today. A present but invalid field (wrong type, non-integer token count, negative, non-finite) is omitted from its slot and named in `meta["usage_invalid"]`, a sorted list of field names. This key appears only when something is invalid. So a NaN or negative cost, which is stored today, will move into `usage_invalid`. That change is listed for Kevin. |
| F3 | `JevBackend` copies the returned probability map without checking its keys against the criteria sent; an echoed API key reached Kevin's records | `:444`: `probs if isinstance(probs, (dict, list))`; Node passes it through unchecked too (`openrouter_backend.mjs:203`) | `_parse` receives the criteria sent. `distribution` is copied into `meta` only if it is a dict whose keys are a subset of the criteria and whose values are finite numbers in [0, 1], with `bool` rejected. Otherwise it is omitted and `meta["reply_invalid"]` names `"distribution"`. If `choice` is not in the criteria, the reply text is returned as **empty** and `reply_invalid` names `"choice"`. The returned value never enters `meta`, the reply text or an error message. Why this form: Kevin's config classes an unusable reply as one that "uses up the opportunity and submits nothing", and an empty reply fails their strict parser, so today's classification is kept. Raising `BackendError` would instead make it an infrastructure error, retried up to `infra_retries: 2` as paid calls before the run halts. Jim chose the empty-reply form (K6-D9, R8), provisionally; Kevin approves or edits it through the memo. The list form of probabilities appears in no fixture or record on disk, so it becomes invalid; whether the API can ever return it is UNVERIFIED (no API docs on disk). |
| F4 | `_Base` stores `dict(profile)`, a shallow copy | `:166`; accessor `:192` | Deep copy through a JSON round trip. Correction: at the tag, a caller's nested `reasoning` does **not** change a sent request, because `_serialize_settings` deep-copies it (:285). The effect is on `.profile` and on any later re-check. K1 X1 covers the accessors and the snapshot. |

**Security conditions (from `@security`):**
- Error and marker text names fields only, never values. `scrub()` stays as a backstop only: it catches the
  exact key or `Bearer …`, and misses a truncated or re-encoded key.
- The K8a memo asks Kevin whether the echoed key in their test was a real key. If it was, the key is rotated,
  and their records are scanned for it at K9 step 1 intake.

## 2. Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | orchestrator | Branch `ac-k-harness` from `main`; record the sha256 of `openrouter.py` at the tag | branch | K-plan CSVs exist (Rule 9) |
| 2 | primary-producer | F1 + tests: an absent price, a negative price, NaN, `"inf"`, a non-numeric string and a bool each raise; both existing snapshots return the same values as before | `openrouter.py`, `tests/test_openrouter_k3.py` | 1 |
| 3 | primary-producer | F2 + tests: Kevin's examples, plus NaN, negative and infinite costs, give `usage_invalid`; well-formed replies and replies with absent fields give `meta` byte-identical to the tag | same | 1 |
| 4 | primary-producer | F3 + tests: an extra key, a key-shaped string, a choice outside the criteria, a non-finite value, a bool value and the list form each give `reply_invalid`, and the value appears nowhere in `meta`, the reply text or the exception text | same | 1 |
| 5 | primary-producer | F4 + test: mutating the caller's nested `reasoning` after construction does not change `.profile` (this fails at the tag and passes after the fix) or `build_request()` (a guard; it passes at both) | same | 1 |
| 6 | orchestrator | Byte-identity check of `meta` on well-formed replies against **Kevin's recorded receipts** where the merged `experiment1/results` hold them, plus our fixtures; rerun `a12_compat_check.py` and root `pytest` | pass record | 2–5 |
| 7 | `@code-hygiene`, `@technical-validator` | Audit | findings | 6 |

## 3. Acceptance

- Each of Kevin's reproductions, as described in the letter, is a named regression test that fails at the tag
  (F4's accessor test included) and passes after the fix.
- On well-formed replies, K3 alone leaves `meta` byte-identical to `harness-a12-v1`. K1 then adds the two
  digests, which are always on (K6-D3b). K3's only changes are on invalid input:
  `usage_invalid`, `reply_invalid`, and NaN or negative costs no longer stored. These are listed in the K5
  manifest as **changes Kevin must accept** (K6-D9).
- No new root `pytest` failures; the compatibility check passes.

## 4. Notes

- All four fixes ship in K5's single tag, because `openrouter.py` is in Kevin's pinned set.
- Kevin may keep reading the raw response. The memo offers `usage_invalid`, `reply_invalid` and
  `endpoint_tariff()` as replacements, without requiring them.
- The K8a memo asks Kevin for their exact round-6/7 reproduction inputs. When they arrive, they are added
  verbatim as regression tests.
