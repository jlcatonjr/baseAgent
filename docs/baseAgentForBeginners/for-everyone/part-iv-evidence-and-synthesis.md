# Part IV — What it costs, and why it's safe

## What the stronger locks cost {#S7}

Safety isn't free, but the surprising news is *how little* the good options cost. Measured against an
ordinary, unprotected run of the same simulation:

- **The tamper-proof key** (the everyday strong option) costs about **one percent** — you would never
  notice it.
- **The sealed room** costs roughly **twelve times** more work per character-step. That's the real price
  of a wall the outside world can't cross — so you use it only for characters you don't trust.

The lesson in one sentence: **you don't pay much for safety itself — you pay for the sealed room, and
only when you actually need one.** These figures come from real measurements; the exact speed depends on
the computer, but the *relationships* between the options hold steady.

## Why it's safe — the whole story {#S9}

Pulling it together, here's why the system can be trusted, layer by layer:

| The safeguard | What it protects against |
|---|---|
| **Everyone carries only their own keys** | a character reaching something it was never given |
| **Each key does the least it can** | a character quietly using more than it should |
| **The honour system / automatic checks** | honest mistakes in trusted characters |
| **The tamper-proof key** | a character copying or forcing its own key |
| **The sealed room** | untrusted code reaching the outside world |
| **The AI advisor kept in check** | an AI reaching past what its character is allowed to do |

Every safeguard is the same idea seen from a new angle: **hand out only the keys that are needed, make
each key as narrow as possible, and choose a lock strong enough for how much you trust the character.**
Because the safety lives in this *structure* — not in hoping each character behaves — the system stays
trustworthy even when some of its characters are driven by outside intelligence you can't vouch for.

*(Want the technical version, with the exact measurements and the code? See the
[Reference edition](../reference/).)*
