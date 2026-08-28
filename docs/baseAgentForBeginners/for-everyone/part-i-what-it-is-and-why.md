# Part I — The big idea

## What the system is for {#S1}

baseAgent is a tool for building **simulations made of many small characters**. Each character follows
simple rules on its own, and interesting patterns appear from the crowd — neighbourhoods that sort
themselves, markets that settle on a fair price, populations that level off at what the land can feed.
Scientists use simulations like these to study how big patterns grow out of small, local behaviour.

The system is built around one promise: **every character can only do what it was explicitly handed a
key for.** There are no back doors, no secret shortcuts. If a character can look at its neighbours or
trade in a market, that's because it was given a specific key for exactly that — and nothing more.

Why does that matter? Two reasons:

- **It stays fast.** Ordinary characters carry only the few keys they need, so you can run millions of
  them cheaply.
- **It stays safe.** Sometimes a character is steered by an outside "advisor" — today, an artificial-
  intelligence model — that you can't fully trust. Because the character still only holds its own small
  set of keys, even a misbehaving advisor can't reach anything it wasn't already allowed to touch.

That's the whole philosophy: **hand out only the keys that are needed, and no others.** Everything else
in this book is just that idea, applied carefully.
