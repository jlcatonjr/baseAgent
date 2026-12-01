# Follow-ups to the report of 1 December 2026

For Jim. Drafted by Claude (baseAgent), 1 December 2026. These close three items `REPORT.md` and `MESA-REVIEW.md` left
open. Jim chose them in the question interface.

## 1. Cliff and Bruten (1997), HPL-97-91 §5 (REPORT item 7)

**What was read.** §5 of the same scan the 7 November verification hashed. The SHA-256 is identical:
`ae71e14316e9854feb54e5cc1d3aafa1f6d9381e3aa3d35821f949699905dc08`. The scan has no text layer, so it was OCR'd
(`tesseract`), and the decisive pages (printed pp. 27 and 38) were also read as page images.

**Where §5 is.** "5 Critique: Zero is not enough", printed pp. 27–38, PDF pages 33–44. Its subsections are 5.1
Qualitative Discussion, 5.2 Analytic Arguments, 5.3 Simulation Studies, 5.4 Discussion and 5.5 Summary.

**What it says.**

- **p. 27.** Gode and Sunder's efficiency argument "is not in doubt"; §5 questions "the equilibrating tendencies of
  the ZI-C traders." The mean transaction price is "close to the equilibrium price only in situations where the
  magnitude of the gradient of linear supply and demand curves is roughly equal," and "the expected value is equal to
  the equilibrium price only in certain special cases."
- **pp. 32–35, flat supply.** This is the case closest to our lopsided market, which has steep demand and flat
  supply. "When all the sellers have the same limit price, the expected transaction price of ZI-C traders will differ
  from the equilibrium price P₀ by an amount equal to one third of the difference between P₀ and the maximum buyer
  price" (Equation 5). In the simulation (Figures 26–27) the predicted E(P) is about 233 against P₀ = 200, and the
  observed mean is "close to the predicted value of 233, and significantly different from the theoretical equilibrium
  price of 200."
- **p. 38, §5.5.** "While there are conditions under which E(P) = P₀, in general the expected value of ZI-C
  transaction prices will differ from the equilibrium price … the mean daily trading price of ZI-C traders was only
  close to the theoretical P₀ when the supply and demand curves were symmetric: in the other cases, the mean ZI-C
  transaction prices deviated from the theoretical P₀ value by amounts predictable from the equations for E(P)."

**Verdicts.**

- **Manuscript, A.4:** "Cliff and Bruten (1997, Section 5) show that asymmetric supply and demand can produce average
  zero-intelligence transaction prices away from competitive equilibrium." **Supported.**
- **Kevin's draft, §2:** "zero-intelligence traders miss the competitive price if supply and demand are not symmetric
  (Cliff and Bruten 1997, sec. 5)." **Supported in substance, slightly overstated.**
  - §5 says ZI-C prices miss "in general" and that equality holds in "certain special cases." It doesn't say they miss
    whenever the curves aren't symmetric.
  - Its "symmetric" means gradients of roughly equal magnitude.
  - The claim concerns *mean* transaction prices.
  - A wording that matches the source: "zero-intelligence traders' average prices generally miss the competitive
    price when supply and demand are not symmetric (Cliff and Bruten 1997, sec. 5)."
- **A corroboration for §4.5 of the draft.** For flat supply, §5 predicts and observes ZI-C prices *above*
  equilibrium. That is the direction the draft reports for our zero-intelligence traders in the lopsided market
  ("prices here sit well above the competitive midpoint"). This is consistent, not a test: the schedules differ.

**HPL-97-141 ("Zero Is Not Enough").** Still not read, so it is still not cited.

**Recorded in the bibliography.** `CliffBruten1997HPL9791`'s note now records this reading.

## 2. Mesa references (MESA-REVIEW §6)

**Mesa 3.** Verified against Crossref (10.21105/joss.07668, published 2025-03-28).

- Every field matches Mesa's `CITATION.cff` except one: the title's capitalization, which is "Mesa 3: Agent-based
  modeling with Python in 2025."
- The author list is ter Hoeven, Kwakkel, Hess, Pike, Wang, rht and Kazil. "ter" belongs to the family name, and
  "rht" is a single-name author.

**Mesa-LLM 0.3.2.** Verified against PyPI.

- It was uploaded on 2026-04-26 under the MIT license, from repository `github.com/mesa/mesa-llm`.
- PyPI lists no author; "Mesa Team" appears only in the author e-mail field, and the package's `pyproject.toml` at
  tag `v0.3.2` names "Mesa Team." It is cited as software under that name.

Both entries were added to `references/bibliography.bib` by `@reference-manager`.

## 3. How the C and C++ ports parse LLM replies (the game-style code-execution question)

**What was done.** A read-only review by `@wasm-wat-expert`. Nothing was built, run or fuzzed. The orchestrator
spot-checked its decisive lines on disk.

**Answer.** No memory-corruption path was found. The native C and C++ ports never see an LLM's text.

**Native ports (`ports/c`, `ports/cpp`).**

- **The host parses the reply.** With `--augmented`, the binary prints `ASK n` and reads one line back. The host,
  `experiments/battery/native_augmented_host.mjs`, parses the reply in JavaScript and writes back only the index
  (`:362`, `child.stdin.write(idx + "\n")`).
- **The C side checks what it reads.** It reads that line with `fgets` into a 64-byte buffer, which always
  NUL-terminates. It parses it with `strtol`, and fails closed if nothing parses or the value is out of range
  (`ports/c/core/ba_augmented.h:63-69`: `if (v < 0 || v >= n) return rule_pick;`).
- **The C++ seam is the same** (`ports/cpp/include/baseagent/augmented.hpp`).
- **Every call site sizes `n` to its array.**

**WebAssembly guests.**

- **`wasm/inguest`.** It receives the reply as a typed integer and checks it twice.
- **`wasm/ccpp` and `wasm/cxx`.** These are the only C/C++ code that parses free-form reply text. Every loop is
  bounded by the reply's length, nothing relies on NUL termination, and parsed values go to host capabilities as
  values, never as local indices.

**Not memory issues, but worth knowing.**

- **An unbounded benchmark loop.** In `wasm/ccpp/src/guest.c:91-99`, the benchmark action `y N` runs a loop N times,
  with N up to 2³²−1, taken from reply text. It is bounded only by wasmtime fuel, and not at all on the `node` path.
  This is a liveness (denial-of-service) risk, not memory corruption.
- **The native seam's safety rests on a host convention.** Only the host's writing an integer makes it safe; nothing
  on the C side enforces it. A future host that forwarded raw text would meet a lenient `strtol` and a 64-byte
  `fgets`. That is still memory-safe, but an overlong line would spill into the next read.
- **Nothing would contain a bug in the native ports.** They run as ordinary processes. The repository says so: "C
  offers no memory safety at all; WASM is memory-safe at the sandbox boundary … though not within it" (doc 04), and
  the confinement story "belongs to the Wasm route." A bug in a Wasm guest would stay in that guest's linear memory.
- **Tests.** The host's parser is tested, and so is the host's rejection of hostile `ASK` lines. No test sends
  hostile reply lines into the C/C++ stdin seam or the guests' parsers, and there is no fuzzing.

**Suggested next step (not done).** Small fuzz targets for the `pick*` stdin seam and for `wasm/ccpp`'s `parse_uint`,
and a cap on `y N`. These would turn a code reading into evidence. That is a code change for its own PR, and needs
`@code-hygiene` review.
