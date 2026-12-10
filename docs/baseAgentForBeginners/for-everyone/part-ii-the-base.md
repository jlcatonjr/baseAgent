# Part II — The pieces

## The characters {#S2}

Each character in a simulation is simple: it has a little bit of memory, and a rule it follows every
turn. A timekeeper lets each character take its turn. The unusual thing — the thing that makes this
system special — is what a character *can't* do: it has **no master key** and **no secret access** to
the world. It can only ever use the specific keys it was handed. So anything a character does is
something it was clearly, deliberately allowed to do.

## The keys {#S3}

Think of each ability as a **key to one specific door**. A character's whole set of keys is called its
**endowment** — and that set is the entire extent of what it can do.

Two things make these keys special:

- **Each key opens exactly one door.** A character isn't given "run of the building"; it gets a key to
  its own small area.
- **A key does the least it can.** A "look at my neighbours" key doesn't let a character grab its
  neighbours — it only answers a narrow question, like *"how many of the people near me are similar to
  me?"* A "trading" key lets a character make an offer and see the going price, but never peek at
  everyone else's private plans.

```mermaid
flowchart TD
  Model["The organizer<br/>(sets up the world)"] -->|hands out keys| Ring["a character's keyring<br/>(its only abilities)"]
  Ring --> Do["the character can do<br/>exactly these things"]
  Do -.no key for.-> X["everything else<br/>(locked, unreachable)"]
```

The **organizer** of the simulation is the only one who makes keys, and it hands them *down* to the
characters. Characters never forge their own keys or quietly pass powers around. Giving a character one
extra key — the ability to "ask an AI advisor" — is exactly how an AI-driven character is created
(Part III).

## Three famous examples {#S4}

The system comes with six simulations (corrected 2026-10-28). Here are three classic ones, each a well-known result that appears just from
characters following narrow rules:

- **Neighbourhoods that sort themselves (Schelling).** People prefer that *some* of their neighbours are
  like them — only a mild preference. Yet run it forward and the map splits into strongly separated
  areas. Nobody wanted full separation; it emerged anyway.
- **Living within the land's means (Sugarscape).** Characters gather food, spend energy, and can starve.
  The population naturally levels off at what the landscape can support — and a gap between richer and
  poorer characters appears, from identical rules plus a bit of luck in where each started.
- **Fair prices from random traders (zero-intelligence traders).** Traders make *completely random*
  offers, limited only by their budget. With no cleverness at all, prices still settle near the fair
  market value. The fairness comes from the *rules of the game*, not from smart traders.

Each character in these examples holds only its small keyring — a "look at neighbours" key, or a
"trading" key — and the famous pattern appears all the same.

## The same idea, many forms {#S5}

The system can be written in several programming languages, but the idea is always identical: characters
with narrow keys. A key looks a little different under the hood in each language, but it always does the
same job — one door, least power. That's why results can be compared across versions, and why a single
viewer can show a simulation no matter which language produced it.
