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

1. **The plans and the "brain" are built; the strongest walls aren't fully installed yet.** The part
   that *decides* what each helper is allowed to do — checking every request, setting limits, cutting off
   access — is built and tested. But the tamper-proof walls that would make it truly unbreakable are, in
   the current version, **not yet fully wrapped around it.** So think of today's system as a solid,
   working blueprint — a strong foundation — rather than a finished, ship-it product.
2. **There's one leak nobody can fully seal.** An AI helper has to be allowed to talk to its
   AI model — and that same conversation can be used to *smuggle information out*, hidden inside the
   questions it asks and the answers it gets back. You can **watch and limit** that conversation, but you
   can't completely stop it. So "safely confined" here honestly means "locked down *except* for that one
   supervised conversation" — never "can't possibly leak anything."

In short: a strong and honest foundation, well-suited to the job — but treat it as something to build on
and finish, not as a finished product to trust blindly on day one.
