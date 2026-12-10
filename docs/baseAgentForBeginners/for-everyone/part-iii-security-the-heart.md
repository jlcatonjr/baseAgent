# Part III — Keeping it safe

## How strong are the locks? {#S6.0}

Every character carries only its own small keyring — that's the safety idea. But a key is only as good
as the lock behind it. baseAgent offers a range of "locks," from a simple honour system to a sealed,
guarded room. The choice is about **trust**:

> The keys are the same everywhere. What changes is **how hard it would be for a character to cheat** —
> and you pick a stronger lock only when you trust the character less.

The next few sections walk from the gentlest to the strongest, in plain terms.

## The honour system {#S6.1}

The simplest setting: you *trust* the characters because you wrote them yourself, so a light touch is
enough. In some cases the tools even prevent mistakes automatically, the way a well-designed appliance
won't let you plug something in the wrong way. This is cheap and fine for ordinary, trusted characters —
the vast majority.

## A tamper-proof key {#S6.2}

The next step up: a key a character can *use* but cannot copy, pick, or pry open. Even a character that
tries to misbehave simply can't get more than its key allows. The pleasant surprise is that this
tamper-proof key costs almost nothing — the simulation runs at practically full speed. It's the natural
choice whenever you want real assurance without slowing things down.

## A sealed room {#S6.3}

The strongest setting in everyday use puts a character inside a **sealed room** — no windows, no doors
except the ones you install, no way to reach the outside world unless you specifically hand something in.
Even if the character is faulty or hostile, the trouble stays inside the room.

```mermaid
flowchart LR
  Outside["the real world<br/>(files, network, other data)"]
  subgraph Room["a sealed room"]
    Char["an untrusted character"]
  end
  Outside -->|only what you hand in| Char
  Char -.cannot reach out.-> Outside
```

This is what you use for characters whose code you *didn't* write and don't fully trust. It's the safest
common option — and, fittingly, the one that costs the most, because everything the character does has to
pass through the sealed wall. You pay for that wall only when you need it.

## The AI advisor, kept in check {#S6.6}

The most modern case: a character whose choices are suggested by an artificial-intelligence model. The
AI is treated as an **outside advisor you don't fully trust**, and it's kept in check three ways:

1. **The advisor holds no keys.** It can *whisper a suggestion* to the character, but it has none of the
   character's abilities itself.
2. **Its suggestions are just words.** If the AI says "move here" — or even "delete everything" — that's
   only a sentence. The character can act only through the keys it already holds, so the AI can never
   cause something the character wasn't already allowed to do.
3. **A trusted guard checks every request.** Before the character even reaches the advisor, a guard on
   the trusted side reviews the request and can limit or cut off access.

```mermaid
flowchart LR
  Char["character"] -->|asks| Guard["trusted guard<br/>(checks every request)"]
  Guard --> AI["AI advisor"]
  Guard -->|answer = just words| Char
  Char -->|acts only with its own keys| World["move / trade / …"]
```

So an AI can *influence* what a character does, but it can never *reach past* the character's own small
set of keys. That is what makes "an AI-driven character" safe to include at all.
