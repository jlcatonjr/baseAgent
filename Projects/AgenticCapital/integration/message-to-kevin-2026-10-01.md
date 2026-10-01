**Subject:** Re: Experiment 1: screening at both temperatures; next steps

*Draft for Jim to review and send.*

Hi Kevin (cc John),

Thank you, and thanks for the quick turnaround.

- **The temperature-0 screen:** let's screen at both temperatures, as you suggest. The extra 240 calls per model are
  cheap, and it catches a model that formats well at one temperature but not the other. Haiku's temperature-0 screen
  uses its documented carve-out (temperature 0 sent alone), and Jev has no temperature-0 variant.
- **Gemma and the interim pin:** noted, thank you. Nothing in the breadcrumbs needs reverting.

**Next on my side:** finishing the production layer. That means moving it onto the harness's sealed backends, with
the session and receipt checks and the conformance gate before every screen; making it safe for runs in parallel;
completing the seam, so that `Run` receives its decider; and building the two-temperature screen into the
production entry points. Your 136 tests remain the gate throughout.

This changes the harness again, so it brings one more interim pin, again in its own commit for your approval. Then,
once your v2.9 and v0.8 arrive and I've reviewed them, I'll cut `harness-a12-v2` with gemma's snapshot in it, and
you re-pin once, to v12.

Best,
Jim
