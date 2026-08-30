# Part V — Cost & evidence

## What the WASM boundary costs (measured)  ✅ {#W14}
<!-- dial: E=Light — render per audience-profiles.md; do not add facts not in SKELETON W14 -->
<!-- canonical facts to project:
  1. Measured this session (this machine; **ratios are structural**, absolute ns vary by host, from
  2. With **real compute in the guest**, native wasm runs **~2.45 ns/iter** vs JS-in-wasm **~136 ns/iter**
  3. **The lesson:** you **don't pay for confinement** (in-realm SES is ~free); you **pay for the wasm
  4. The ~12× and ~176× are the **Component-Model boundary tax** (handle acquire/borrow/drop + the `ask`
-->

Strong protection is not free, and we measured what it costs so the trade-off is a decision with a price attached rather than a guess. The lightest in-room hardening is almost free — around one percent slower. The sealed room itself is where the real cost sits: putting a worker behind those walls and slots makes each step of its work roughly a dozen times slower, and the most heavily-protected double-locked JavaScript room is slower still. These are relative figures measured on one machine; the exact speeds vary by computer, but the *ratios* hold.

The plain lesson is a reassuring one: you don't really pay for the safety *rules* — you pay for the sealed *room*, which is what gives you serious isolation of code you don't trust. And, crucially, we only pay that price where it is actually needed: the AI-augmented workers, which handle the untrusted, AI-driven work, go in the room and bear the cost; the plain, ordinary workers stay outside the room and stay fast and cheap. So the extra expense lands exactly where the extra risk is, and nowhere else.

```mermaid
graph LR
    P[Plain worker] --> F[Fast & cheap<br/>no room needed]
    A[AI-augmented worker] --> R[In the sealed room<br/>pays for strong protection]
```
