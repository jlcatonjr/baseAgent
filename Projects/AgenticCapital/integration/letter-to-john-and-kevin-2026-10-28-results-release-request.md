**Subject: Experiment 1: please release the results to me, and four smaller items**

John, Kevin,

I'd like to see Experiment 1's results. Under D9 that is your release to give, not mine to take, so I'm asking for it
here, with four smaller items that depend on it or travel with it.

## 1. The release (D9, T5-2): for both of you

D9 says I stay unexposed until the two of you release the results, and T5-2 says that release also covers publication
(integration plan, `PLAN.md` lines 23, 458, 506 and 514). I'm asking for:

- **Reading:** me, and the agents in my sessions, may read the four models' registered analyses now on `main`
  (`results/t51/<model>/ANALYSIS.json`). The per-run result files, journals and call logs stay as they are until you
  say otherwise.
- **Publication:** Jim, Kevin and John only (including private claude.ai pages shared among us) until Kevin's paper v1.0
  is out; public after that.

If you'd rather scope it differently, for example reading now and publication later, or some models before others,
please say so. Either way, a security review is logged before anything is read.

One cost, so it's on the table: on 10 October I asked that the decisions still open then not rest on judgement from
anyone who had seen the results, which made me the unexposed one. Once I've seen them that ends. If there's a decision
you still want me to make unexposed, please tell me before you release.

## 2. The release to agents: for John

Merging the `exp1/t51-results` branch into `main` (PR #260, 26 October) was, under the security review of 20 October,
"the D9 release to agents". That release covers Kevin's agents only; the same review says "Jim's agents unchanged",
which is why item 1 is a separate request. It needs your concurrence, recorded or logged as a departure, and I couldn't
find it on record. Do you concur? A one-line reply is enough.

## 3. The script-prompt battery: for both of you

The basic script-prompt battery (one model, a small spend cap, outside Experiment 1's results and ledger) is waiting on
your D9 view. Two questions:

- May it be run now, or should it wait for the v1.0 release? (I'll propose the model, worlds, menus, size and spend
  cap separately.)
- May its results be compared with Experiment 1's LLM-arm results once you've released them to me?

## 4. The results write-up: for Kevin

I'm preparing a short reader's guide to the results, as a companion to your paper's Results section, not a
substitute. It quotes the spec's own decision rules for every label the analysis can produce, keeps the models apart,
and carries every departure and withdrawal label. It introduces no verdict of its own. Two requests:

- Could you send your outline of the Results section (headings are enough), so the guide follows it?
- Later I'll send you the table that maps each label the analysis code can produce to the spec's rule text, for review.

Until the release, the guide is built and tested on synthetic data and on my own earlier runs, clearly marked as not
Experiment 1's.

## 5. Two small things: for Kevin

- **Spec citation.** Part A still carries `[verify: Gode and Sunder 1993]` (the sentence on zero-intelligence traders
  capturing nearly all the gains from trade). The source is verified in the project bibliography (key
  `GodeSunder1993`, *Journal of Political Economy* 101(1): 119–137, DOI 10.1086/261868). The suggested replacement is
  `(Gode and Sunder 1993, 119)`. It's your spec, so it's your edit.
- **The alignment branch's merge checklist.** I'd like to add one item to `BRANCH_PLAN.md`: "Docs follow-up: once the
  branch's ZI template and script-prompt changes reach `main`, update the site pages that describe them (the ZI
  traders and CDA market model pages, the tutorial's version note and the who-is-it-for page)." Is that all right
  with you?

## What I need back

1. Both: the release, and its scope.
2. John: concurrence with the release to agents.
3. Both: the battery, now or after v1.0, and whether it may be compared.
4. Kevin: the Results outline.
5. Kevin: OK on the checklist item.

Thanks,
Jim
