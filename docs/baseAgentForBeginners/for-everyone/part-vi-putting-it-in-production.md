# Part VI — Using it in the real world

## The idea: running AI helpers on a server, safely {#S12}

Here's a very practical reason to build all this. Suppose you want to run **AI-powered characters on a
server** — little programs whose decisions come from an artificial-intelligence model — and you don't
fully trust them. The whole "everyone carries only their own keys" design is meant for exactly this: you
can let an AI helper run, while making sure it can only ever touch what you handed it a key for.

Because only the AI-driven characters need the strong locks, you don't slow everything down — you pay
for safety just where an untrusted AI is involved. So the idea is sound, and the design is a good fit
for it.

## What the system assumes {#S13}

To keep an untrusted AI helper safe, the system is upfront about a few things:

- **It assumes the worst about the AI.** It treats the helper as if it might try to misbehave — snoop on
  its neighbours, hunt for passwords, or leak information.
- **It trusts the building, not the tenant.** The safety depends on the server itself (the "building"
  with its locks and sealed rooms) being sound and set up correctly — *not* on the AI behaving.
- **It blocks the doors by default.** A helper gets no access to the outside world — no internet, no
  files — unless someone deliberately hands it that specific key.

## Is it ready to use? And the one leak that can't be sealed {#S14}

Two honest things to know:

1. **The "brain" and the walls are now built — and tested on a real computer.** The part that *decides*
   what each helper may do (checking every request, setting limits, cutting off access) was already
   tested; and now the tamper-proof walls are shown working too. On a real test machine, a helper was run
   **sealed in its room, cut off from the internet, and with a hard cap on how much memory and computing
   it could use** — and a helper that tried to hog memory was stopped cold, while its every request stayed
   supervised. So the safety pieces aren't just a plan anymore; each one has been switched on and checked.
2. **There's one leak nobody can fully seal.** An AI helper has to be allowed to talk to its
   AI model — and that same conversation can be used to *smuggle information out*, hidden inside the
   questions it asks and the answers it gets back. You can **watch and limit** that conversation, but you
   can't completely stop it. So "safely confined" here honestly means "locked down *except* for that one
   supervised conversation" — never "can't possibly leak anything." To keep everyone honest about this,
   the project now keeps a short **written list** of the handful of things that can never be fully
   sealed — this leak, and the fact that you have to trust the computer itself — and an **automatic check
   refuses to let anyone quietly describe them as "fixed."**

In short: the safety mechanisms are built and proven to work. What's *not* finished is the surrounding
"front desk" around them — a secure place to keep passwords, the single supervised phone line to the AI,
and the machinery to serve many customers at once. That's ordinary construction work, not a question of
whether the locks hold — those have been tested. Treat it as a strong, proven core still being built into
a full product, and remember the one leak above that never fully closes.
