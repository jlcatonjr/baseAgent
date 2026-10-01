**Subject:** Re: Experiment 1: screening at both temperatures; next steps

*Draft for Jim to review and send.*

Hi Kevin (cc John),

Thank you, and thanks for the quick turnaround.

- **The temperature-0 screen:** let's screen at both temperatures, as you suggest. The extra 240 calls per model are
  cheap, and it catches a model that formats well at one temperature but not the other. Haiku's temperature-0 screen
  uses its documented carve-out (temperature 0 sent alone), and Jev has no temperature-0 variant.
- **Gemma and the interim pin:** noted, thank you. Nothing in the breadcrumbs needs reverting.

**The production layer is now converged, and it's on `main`.** It runs on the harness's sealed backends. Before
any model call, the session check, the receipt check and the conformance gate all run, and no production path can
bypass the gate. Each plan approval is bound to the parameter fingerprint it was approved under. Runs in parallel
are safe, with tests showing 4 workers give the same results as 1, run by run. `Run` now receives its decider, and
the screen runs at both temperatures: pilot and confirmatory runs require a passed screen at every temperature they
use.

Your tests (now 57 + 69 + 26) pass, and the 44,000 control runs reproduce with identical cell means.

**Two things for your approval:**
1. **A new interim pin** (`ac-k12-test-pin`, `4112786`), in its own commit. It replaces `35af68a`, because the
   convergence uses the harness's newer backends.
2. **A change to your spending rule for claude-haiku-4.5 on Bedrock.** Bedrock's tariff lists cache-write prices
   above the input price, plus a web-search charge, and the rule refused them. Our sealed requests can't trigger any
   of these, since they carry no cache markers, tools or plugins. So the rule now treats them as unreachable,
   checked against the actual sealed request, and keeps the reservation at the input price. A guard halts the model
   if a receipt ever reports cache-write or web-search usage. The cost-above-reservation guard depends on
   OpenRouter reporting `usage.cost`, and a receipt without it is now flagged. This change is in its own commit, so
   it can be reverted on its own.

Two placeholders wait on your v2.9: the screening threshold at each temperature, which uses the existing cutoff for
now, and the v12 config with the new profile keys. Until v12 arrives, the gate refuses all production work, which
is the intended fail-safe.

The layers, with the commit for each item, are here:
https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/kevin-2026-09-30/K12-revision-breadcrumbs.md

Then, once your v2.9 and v0.8 arrive and I've reviewed them, I'll cut `harness-a12-v2` with gemma's snapshot in
it, and you re-pin once, to v12.

Best,
Jim
