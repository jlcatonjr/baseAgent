**Subject: baseAgent's user docs: what they're for, and two things I'd like you to check**

Kevin, John,

baseAgent now has user documentation that answers three questions: what baseAgent is, who it's for, and how to use
it. It's on the docs site (PR #264). Here is what it does and doesn't do, and where it touches Experiment 1.

## What the docs are for

The docs site already explained *how* to use baseAgent: installing it, the six models, the guides and the API. It
didn't say *what* baseAgent is in one place, and nothing said *who* it's for. The new pages fill those gaps:

- **The home page** now states what baseAgent is in one paragraph. Every agent is first an ordinary agent-based-model
  object. An LLM or the Goose harness is an optional capability that a model may grant to some agents and not
  others. The first screen then says who it's for and how to start. After that, it explains why capability security
  matters for models that mix many plain agents with a few LLM-driven ones, with the current limits stated beside
  each claim.
- **Who is baseAgent for** is a new page. It covers four audiences:
  - ABM modellers coming from NetLogo, Mesa, MASON, Repast or Agents.jl;
  - economists running LLM-trader experiments, including anyone re-running Experiment 1;
  - experimental economists coming from z-Tree;
  - security and object-capability researchers.

  For each, it gives the question they bring and a route through the existing pages. There is also a route for
  contributors, and a section on when *not* to use baseAgent. That section says plainly that the reference
  implementation isn't yet a safety boundary for untrusted agents in production.
- **An FAQ** covers installation, versions, whether you need an LLM, what plain agents cost, the ports, and how
  baseAgent relates to the other frameworks.
- **Corrections** to older pages: the tutorial now says which version each route runs on, and the beginners' handbook
  and glossary now give the right model count and Experiment 1's real pins.

The docs describe `main` (baseAgent 1.x). They don't describe the alignment branch, so the pages on the ZI template
and the script prompt will need a follow-up when that branch merges. I've suggested adding that to the branch's merge
checklist in my letter of today.

## Where they touch Experiment 1

The docs treat Experiment 1 as a worked example of the design, never of its results:
- They give its question, its design and how its records are pinned. The v15 control record was made at baseAgent
  v0.1.0; the final runs pinned v0.2.3 (configuration v16), v0.2.6 (v19) and v0.2.7 (v20).
- They say that its control runs reproduce exactly, and that its LLM arms can be re-run under the runbook but not
  reproduced to a trace hash.
- They state no outcome, and they won't until you release the results.

The results themselves belong in your paper. The reader's guide I'm preparing (PR #265) is a companion to it and is
not part of these docs.

## Two things I'd like you to check

1. **The Experiment 1 sentences.** They are on the "Economists running LLM-trader experiments" section of the
   who-is-it-for page, in the FAQ's Experiment 1 answer, and in the tutorial's version note. Our methodology check has
   read them, but they describe your experiment, so I'd like you to confirm them before the site goes public.
2. **The new glossary entry** for Experiment 1's answers (Follow, Add, Subtract) and cell labels, in
   `Projects/GLOSSARY-market-and-llm-experiments.md`. It quotes Part A v3.7, lines 354–357 and 1324–1332.

The site isn't public while the repository is private. To read it, check out `main` once #264 is merged and run
`mkdocs build --strict`, or open the Markdown pages in `docs_src/`.

One caveat: I haven't yet reviewed the new pages, or the analytics prototypes in PR #266, in depth myself. They passed
our automated checks and several reviews, but please treat them as drafts and tell me anything that reads wrong.

Thanks,
Jim
