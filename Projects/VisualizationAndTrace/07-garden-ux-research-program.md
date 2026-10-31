# 07 — A Garden You Can Learn: A Research Program on Layered Disclosure for baseAgent's Analytics

**Draft v2, 31 October 2026.** Written at Jim's request: "We really need to focus on intuition and learning. The
application needs to be oriented so that components/buttons at each layer contain just enough information to allow
the user to select. Currently, the user is overwhelmed by options that are not well differentiated." He named three
ideas to build on:
- a depth limit on the iPod's menus, attributed to Steve Jobs;
- the introductory level pursued by Takashi Tezuka and Shigeru Miyamoto;
- a box garden that the user can see whole at any time, while picking out what can be explored more deeply.

This report turns those ideas into a research program, then into strategies for the analytics applications built on
`feat/analytics-v1` (06 §12). Plan (main checkout): `tmp/by-week/2026-W44/ux-garden-research-program.plan.md`. v2
answers an adversarial review and a conflict audit (see "Audit record" at the end).

**Exposure.** The measurements in §4 were taken on the synthetic fixtures served by the review server. No
Experiment 1 file was opened.

**Status of the sources.** Academic sources were checked against Crossref on 31 October 2026. Designer interviews
were checked by fetching the page; each `.bib` note records the check. **The designer sources are interviews and
journalism, not studies.** They supply design ideas; the HCI and learning literature supplies the evidence used to
turn those ideas into testable claims (§2). One idea, the iPod depth limit, has no primary source that I could find
(§1.1), so it is treated as a hypothesis to test, not a fact. Where this report reasons beyond what a source tested,
it says so.

## Summary

- **The three ideas are one idea seen from three sides.**
  - **The iPod (depth).** Every screen should offer a few choices that are clearly different from each other and
    clearly say what lies behind them.
  - **The introductory level.** A new user should learn one concept by using the real controls.
  - **The garden.** The whole should always be one step away.
- **The literature supports the core of each idea, with corrections.**
  - **Depth (§2.1).** In the menu studies, *two* levels of moderate breadth (about 8–16 items each) did best, and
    deep, narrow structures did worst, including a three-level one (Miller 1981; Kiger 1984; Larson and Czerwinski
    1998). So three layers is the outer edge of what the evidence supports, not its recommendation.
  - **Clicks and scent.** A practitioner study found that click counts alone predicted little (Porter 2003). Weak
    *scent* fails users: labels that don't say what lies behind a choice (Pirolli and Card 1999).
  - **The introductory level (§2.3).** Guidance that helps novices can hinder experts (Kalyuga et al. 2003), so the
    introduction must fade and be skippable.
- **Today's app is not too deep; it is too broad and poorly differentiated (§4).**
  - **Depth is already shallow.** A run is four choices from the hub with several folders registered (Results →
    folder → experiment → run in its runs table), three with one.
  - **The choices crowd and look alike.**
    - One experiment's views show 25 to 93 controls a keyboard can reach.
    - Every page has seven header links and six experiment views, drawn alike.
    - They mix places (a family, a run), ways of looking (accounting, replay) and tools for other files, with little
      to tell these kinds apart.
- **The central strategy (§6) separates *where you are* from *how you look*.**
  - **Places.** A shelf of experiments, then three places: the Garden (one experiment), the Bed (one family) and the
    Plant (one run). From the Garden, any run is two choices away, matching the two-level evidence.
  - **Lenses.** Each place offers at most three ways of looking at it: run accounting and comparison on the Garden,
    seed replay on the Bed, trace replay on the Plant.
  - **A miniature map** keeps the whole garden in view.
  - **"Garden 1-1"** teaches the one concept everything else rests on, the *family*, in four steps, in the way the
    first level of a game does.
- **The program (§5) tests these ideas before and while they are built.**
  - It starts with interviews and an open card sort, then tree tests and first-click tests, and moves on to small
    formative sessions.
  - Automated budgets (choice counts and depth from the hub) join the Playwright suite, so the app can't drift back
    into clutter.
- **Jim's decisions (§9, 31 October):** research first; domain words only; Jim alone before delivery, then Kevin and
  John (round 2), then public users (round 3); the new design replaces today's pages.

## 1. The three source ideas, and what the sources actually say

### 1.1 The iPod's menu depth (attributed to Steve Jobs)

The idea, as Jim states it, is that the iPod's menus were kept to about three levels, so that any song was a few
presses away. The rule is widely repeated, but web searches on 31 October 2026 found no primary source for it, and no
passage in the books on the iPod's development that the searches reached. **This report therefore uses it as a design
hypothesis, "no target more than three choices away", and §2.1 tests it against the menu-design literature.** Jim
may have a source; if so, it should be added to the bibliography.

### 1.2 The introductory level (Tezuka, Miyamoto)

The best-documented case is World 1-1, the first level of *Super Mario Bros.* (1985).

- **Teach by playing.** Miyamoto describes World 1-1 as a tutorial built into the level. It contains what players need
  to "gradually and naturally understand what they're doing", so that they can "start to play more freely". Once the
  player understands what to do, "it becomes their game" (Kerr 2015, quoting Robinson 2015).
- **The first thing you meet is chosen deliberately.** Tezuka says the team made "the first enemy the player would
  encounter … a Goomba", and that they "created it right at the very end" of development (Iwata, Tezuka and Nakago
  2009). The source says this of the enemy, not of the whole level.
- **One concept per level: introduced, developed, twisted, concluded.** Koichi Hayashida, a later Nintendo director,
  describes building each level around one core concept carried "all the way" (Nutt 2012).
  - The player first learns the mechanic.
  - Then it is developed.
  - Then "there's something of a change-up".
  - Then a conclusion.

  The twist changes how the *same* concept is used; it does not add a new one. Hayashida takes this four-part shape
  from kishōtenketsu, the structure of four-panel comics.

### 1.3 The box garden (hakoniwa)

Miyamoto has described Hyrule, the world of *The Legend of Zelda*, as "a miniature garden that you can put into a
drawer and revisit anytime you like" (Parkin 2017, quoting Miyamoto). The Japanese term commonly given for this is
*hakoniwa*, "box garden". I found that attribution only in secondary sources, so it is not relied on here.

**What the metaphor contributes:**
- the world is **small and bounded**, so it can be seen whole;
- it can be **revisited**, so the user keeps a stable picture of it;
- **within** it, things invite closer looking.

That is the experience Jim describes: the user sees the garden at a high level whenever they want, and can tell from
there which parts can be explored more deeply.

## 2. What the research literature adds

### 2.1 Depth, breadth and scent: what the "three layers" rule gets right and wrong

- **Two levels of moderate breadth did best; deep and narrow did worst.**
  - In menu-selection experiments, the best structures had two levels of about eight items each. Deep structures
    with two choices per level were slowest and most error-prone (Miller 1981; Kiger 1984).
  - In a study of web link structures (Larson and Czerwinski 1998), the three-level structure (8 × 8 × 8) was the
    slowest of those tested.
  - **This is a correction to the heuristic.** The evidence favours two levels of choice. Three is the edge of it, not
    its recommendation.
- **Clicks are not the cost; wrong turns are.**
  - In Porter's (2003) practitioner study, which was not peer reviewed, the number of clicks did not predict whether
    users succeeded or were satisfied.
  - Information-foraging theory gives a reason. People follow the "scent" of labels and cues toward their target, and
    they give up or backtrack when the scent is weak (Pirolli and Card 1999).
  - Each layer is another place to choose wrong, so depth costs most when labels are vague.
- **Count and differentiation both matter, and differently for novices and experts.**
  - For practised choices among known options, choice time grows with the logarithm of the number of options
    (Hick 1952).
  - A novice facing unfamiliar labels has to read them, so each added option costs more, and options that look alike
    or mix kinds cost most. This last point is my reasoning, not a finding of the cited studies. §5 tests it.

**Constructs for this program:**
- **Depth** is the number of choices from the hub to a target, counting every choice the user must make, including
  picking a folder and picking a lens.
- **Scent** is how well a choice's visible content predicts what lies behind it.
- **Differentiation** is whether the options on one screen are visibly of different kinds, and distinguishable within
  a kind.

**The working hypothesis, Jim's sharpened:**
- two choices from the overview of an experiment to any run;
- three from the shelf;
- each choice with strong scent and clear differentiation.

### 2.2 Seeing the garden: overview, detail and context

- **Overview first.** Shneiderman's (1996) "overview first, zoom and filter, then details on demand" already guides
  the analytics catalogue (06 §3).
- **Keeping the overview visible.**
  - Cockburn, Karlson and Bederson (2009) review the designs that keep an overview visible while showing detail:
    separate overview and detail panes, zooming, and fisheye views.
  - A fisheye view shows the nearby in detail and the distant as landmarks (Furnas 1986).
  - The review finds no single design best for every task, so the choice for baseAgent has to be tested.
- **The martini glass.** Segel and Heer (2010) call one narrative-visualization structure the "martini glass": a short
  author-driven opening that narrows to a single path, then opens into free exploration. It is the visualization
  literature's version of the introductory level.
- **A checklist for each layer.** Heer and Shneiderman (2012) give a taxonomy of the interactive dynamics an analysis
  tool provides, which serves as a checklist for what each place must offer.

### 2.3 Learning by doing: the introductory level in the learning literature

- **Training wheels.** Carroll and Carrithers (1984) blocked advanced functions of a word processor during first use.
  Novices finished faster and made fewer errors. This is the experimental ancestor of the introductory level.
- **Scaffolding** is support that lets a learner do what they couldn't yet do alone, and is withdrawn as they become
  able (Wood, Bruner and Ross 1976).
- **Cognitive load.** Unstructured problem solving consumes the working memory that learning needs (Sweller 1988).
  Hence one new concept at a time.
- **Expertise reversal.** Guidance that helps novices can hinder experienced learners (Kalyuga et al. 2003). Their
  evidence is from instructional formats, not software hints; applying it here is an extrapolation. It is the reason
  the introduction fades and is skippable.
- **Games as learning machines.** Gee (2003; 2005) draws learning principles from well-designed games. Gee (2005)
  names two that matter here:
  - **"fish tanks":** simplified systems where the key variables stand out;
  - **"sandboxes":** spaces that feel real but where mistakes are cheap.

  A fish tank is a box garden by another name.

## 3. Design principles derived from §1–2 (the hypotheses under test)

| # | Principle | Source idea | Evidence it rests on |
|---|---|---|---|
| G1 | **The whole is always one step away.** A miniature map of the current experiment is visible on every view of it, and one action returns to the full map. | Garden | Shneiderman 1996; Cockburn et al. 2009; Furnas 1986 |
| G2 | **Two choices from the Garden to any run; three from the shelf.** Places are Garden (experiment), Bed (family) and Plant (run). Every analysis is a *lens* on a place, not a further layer. | iPod | Miller 1981; Kiger 1984; Larson and Czerwinski 1998 |
| G3 | **Each choice carries just enough to choose:** what it is, the one fact that tells it apart from its neighbours, and what is inside it. No more. | iPod, Garden | Pirolli and Card 1999 |
| G4 | **One kind of choice per region.** Places, lenses and settings never share a row, and look different from each other. | Jim's diagnosis | Pirolli and Card 1999 (reasoned, §2.1) |
| G5 | **Depth is visible before it is entered:** a count, a preview or a mark shows what can be explored further from here, and what can't. | Garden | Pirolli and Card 1999; Furnas 1986 |
| G6 | **First use teaches one concept by doing,** with the real controls, introduced, developed, twisted and concluded. | 1-1, kishōtenketsu | Kerr 2015; Nutt 2012; Carroll and Carrithers 1984; Sweller 1988; Gee 2005 |
| G7 | **Scaffolds fade, and can be skipped.** Hints disappear once the action they teach has been done, and experts can turn them off. | 1-1 | Wood, Bruner and Ross 1976; Kalyuga et al. 2003 (extrapolated) |
| G8 | **Settings are stated, not displayed as panels.** Current choices read as one sentence ("mean of price, 90% band, after step 10"), each part editable in place. | Jim's diagnosis | Sweller 1988 (reasoned; tested in RQ5) |

These are hypotheses. §5 says how each is tested, and §8 says how the app keeps to them once they are adopted.

## 4. Baseline: the app as built (measured 31 October 2026)

**Method.** Measured with Playwright at 1,280 × 900 px against the review server's fixtures, using the session
scratchpad's `choices.mjs`.
- **Controls** are the visible links, buttons, selects, inputs and summaries that a keyboard can reach.
- **Above fold** counts those in the first screen.
- **Words** are the page's visible text.

| Screen | Controls | Above fold | Words | Page height (px) |
|---|---:|---:|---:|---:|
| Hub (`analytics/`) | 27 | 27 | 302 | 826 |
| Results, one folder's list | 18 | 18 | 148 | 583 |
| Results, one experiment (Summary) | 25 | 21 | 207 | 1,081 |
| One family | 49 | 33 | 478 | 1,606 |
| One run | 93 | 38 | 286 | 1,448 |
| Run accounting | 38 | 27 | 379 | 1,724 |
| Replay seeds | 69 | 63 | 199 | 1,100 |
| Compare families, Versions, Analysis file, Conformance, Trace replay (opened cold) | 10–21 | 10–16 | 73–217 | 327–1,284 |

**What the numbers and the code show:**

- **Depth is not the main problem.**
  - From the hub, a run is three choices away: Results, the experiment, then the run in the experiment's runs table
    (`analytics/results/results.js`). Picking a folder adds one when several are registered.
  - The hub also links directly to an example run.
  - But reaching *a particular family's* run by its family takes the One family view or the run page's family
    chooser. The direct route is a list of up to 200 runs with no grouping by family.
- **Breadth without differentiation is the main problem.**
  - **Thirteen destinations on every view of an experiment.** There are seven header links, under two small labels
    ("Browse" and "Open a file"), and six experiment views ("This experiment"). All thirteen are drawn as the same
    kind of link.
  - **They mix three kinds of thing.** Places (One family, One run), ways of looking at a place (Run accounting,
    Replay seeds, Compare its families) and tools for other files (Analysis file, Conformance) look alike.
  - **This is the overload Jim describes:** each option is readable, but little says which *kind* of thing it is.
- **The first screens are crowded.**
  - The hub puts all 27 of its controls in the first screen.
  - Replay seeds puts 63 there.
- **No standing overview.** The breadcrumb says where you are (`docs_src/guides/analytics.md` §5), but nothing shows
  the experiment whole once you are inside a family or a run.
- **First use is a reading task.** The hub's glossary defines six terms at once (`analytics/index.html`).

## 5. The research program

### 5.1 Research questions and hypotheses

All rounds are formative: they find problems and choose between designs, and they make no claim of statistical
significance (§5.2).

| RQ | Question | Expectation (formative) | Principles |
|---|---|---|---|
| RQ0 | What do users come to the app to do, and how do they group its contents? | A task list and the users' own groupings, before any labels are fixed | all |
| RQ1 | Does a structure of places and lenses lead users to targets with fewer wrong first choices than today's page set? | Fewer wrong first choices and less backtracking | G2, G4 |
| RQ2 | What must a tile show for a user to pick the right one the first time? | Name + one distinguishing value + a depth cue beats name alone. A sparkline helps only when the distinguishing fact is a trend | G3, G5 |
| RQ3 | Does a persistent miniature map help users get back to the whole and form a picture of the experiment? | Faster returns to the overview; drawn maps that include the families and where the analyses sit | G1 |
| RQ4 | Does Garden 1-1 teach the family concept better than a glossary, without getting in experts' way? | Novices explain and use families correctly without help; experts who skip lose no time | G6, G7 |
| RQ5 | Do sentence-form settings reduce misreadings of what a chart shows, and at what cost in clicks? | Fewer errors when asked what statistic, band and warm-up a chart uses; no more than one extra click for common changes | G8 |
| RQ6 | Is the structure remembered? | A week later, users go straight to where an analysis lives | G1, G2 |

### 5.2 Participants, in three rounds (Jim's decision, 31 October 2026)

| Round | Who | When | What it can answer |
|---|---|---|---|
| 1 | **Jim**, who is wholly responsible for this development | P0–P6, before delivery | RQ0 (the task list), RQ1, RQ2, RQ5 as design reviews by the designer; budgets in the suite |
| 2 | **Kevin and John** | After delivery (P7) | Their first use of the finished app: findability, the miniature map, the settings sentence and Garden 1-1 (RQ1, RQ3–RQ6) |
| 3 | **Public users** | When baseAgent is made public (P8) | Feedback from people new to the app and to baseAgent |

- **Round 1 is a design review, not a user test.** Jim designed the app, so his tree and first-click results show
  whether the structure matches his intent, not whether others will find their way. That makes rounds 2 and 3
  essential, not optional.
- **Round 2 is also the first test of Garden 1-1.** Kevin and John know the experiments but not the redesigned app, so
  they can say whether the introduction helps or gets in their way (RQ4's expertise-reversal side).
- **Round 3 is the first real test on newcomers** (RQ4's novice side). Its instruments (§5.3) should be ready to hand
  out at release: a short task list, the Single Ease Question, and a way to send back a sketch map or comments.
- **Size.** Rounds 1 and 2 are formative and small. Round 3 may be larger, but it is self-selected, so it gives no
  basis for inference.
- **Ethics.** If round 3 collects responses for research rather than as product feedback, it needs the host
  institution's approval and informed consent. Every round uses only synthetic fixtures; Experiment 1 data are never
  shown.

### 5.3 Methods, in the order they are cheapest

1. **Automated inventory (continuous; baseline in §4).**
   - What is measured: controls, controls above the fold, words, and the number of choices from the hub to each
     target, counting the folder choice.
   - Where: every screen, in light and dark themes, at 320, 400 and 1,280 px.
   - The counts become budgets in the e2e suite (§8).
   - This measures clutter, not understanding.
2. **Task interviews and an open card sort (RQ0).**
   - Jim lists what users come to the app to do, which gives the task set for every later method.
   - Jim then sorts cards naming the app's contents (experiments, families, runs, accounting, comparisons, versions,
     replays) into groups he names himself, before seeing the labels in §6. The same open sort goes to Kevin and John
     in round 2 and to public users in round 3, so the labels can be checked against other people's groupings.
3. **Tree test (RQ1).**
   - The bare text tree of today's structure and of the proposed one are each tested with the RQ0 tasks.
   - Scored for success, directness (no backtracking) and first choice.
4. **First-click test (RQ2).**
   - Static mock-ups of a Garden screen in four tile variants: name only; with a count; with a distinguishing value;
     with a sparkline.
   - The first click is recorded for each task. It is cheap to collect, and isolates the tile content from the rest of
     the page.
5. **Task sessions with think-aloud (RQ1, RQ3, RQ5).** Working prototypes, run on fixtures.
   - **Recorded:** task success, time, wrong turns, returns to the map, and the clicks needed to change a setting.
   - **After each task:** the Single Ease Question, a one-item rating of how easy the task was (Sauro and Dumas 2009).
   - **After each chart:** a short check on what the chart shows (RQ5).
6. **Sketch maps (RQ3).**
   - After a session, the participant draws how the experiment and its views fit together. This adapts the drawn
     mental maps Lynch (1960) used to study how people picture a city.
   - The maps are coded openly, for which parts appear and how they connect, not scored against the proposed model.
7. **Delayed retrieval (RQ6).** A week later, the participant is given the RQ0 tasks again with no help and no
   reminder, and the first choice and directness are recorded.
8. **Introductory level (RQ4).**
   - Round 2: Kevin and John meet Garden 1-1 on first use of the delivered app, and say whether it helped or got in
     their way. They can skip it, and the report records whether they did.
   - Round 3: public newcomers meet it with the same unaided tasks and family check. Their feedback shows where it
     fails for people new to both the app and baseAgent.
   - Formative: the aim is to find where either version fails, not to estimate an effect.

### 5.4 Phases and exit criteria

| Phase | Work | Exit criterion |
|---|---|---|
| P0 | Inventory script in the suite; this baseline | **Done 31 October:** `analytics/tests/budgets.json` (a ratchet per page) and `tests/pages/depth.mjs` (hub to run ≤ 4 choices), each caught by a mutation |
| P1 | Task list (draft v2 in `garden-research/task-list.md`, audited against the code and this report), then an open card sort (RQ0) | Task list agreed with Jim; groupings recorded |
| P2 | Tree test of today's and the proposed labels (RQ1); first-click test of tile variants (RQ2) | Proposed tree beats today's on success and directness, or is revised and retested; one tile design chosen |
| P3 | Prototype of the shelf, Garden, Bed and Plant, with lenses and the miniature map, on fixtures, alongside today's pages | E2e and axe clean; budgets met; layouts for one, two and three or more factors and for over 40 families specified |
| P4 | Jim's task sessions on the prototype (RQ1, RQ3, RQ5) | No task where Jim takes a wrong turn at the same place twice |
| P5 | Garden 1-1 and fading, built and checked with Jim (RQ4 is tested in rounds 2 and 3) | Skippable; hints fade; e2e and axe clean |
| P6 | The new design replaces today's pages (decided 31 October); old addresses redirect where possible | Docs and guide updated; suite and budgets clean |
| P7 | Round 2: delivery to Kevin and John, with the task list, sketch-map prompt and Single Ease Question | Their feedback recorded; revisions made |
| P8 | Round 3: baseAgent made public, with an invitation to give feedback | Feedback channel open; findings feed the next cycle |

## 6. Strategies for integrating the concepts into the application

Each strategy names the principle it serves and the files it changes. None is built yet. They are proposals for Jim
to choose from (§9). P1 and P2 may change the labels used here.

### S1. A shelf, three places, and lenses (G2, G4)

**The structure:**

| Level | What it is | Its lenses (at most three) |
|---|---|---|
| **Shelf** | All experiments, grouped by folder in one list, so picking a folder is not a separate choice; plus Versions (the history across experiments), "Compare across experiments" (families from any experiments; Jim, 31 October) and one "Open a file" entry for outside files | — |
| **Garden** | One experiment | Map (default, with its table twin); Run accounting ("did every run finish?"); Compare families |
| **Bed** | One family | Summary (default); Replay its seeds side by side |
| **Plant** | One run | Summary (default); Replay its trace, when the run saved one |

**Why lenses sit where they do.** Each lens sits on the place whose data it reads.
- Compare families reads several families, so it is a lens on the Garden.
- Replay seeds reads one family's runs (`analytics/replay/replay.js`), so it is a lens on the Bed.
- Versions spans experiments, so it belongs on the shelf.

**Depth.** From the shelf, choosing the experiment, family and run makes three choices. From the Garden it makes two,
on the map, then in the Bed. From any Bed or Plant, the miniature map (S2) reaches another family in one choice.

**What changes on screen.**
- **Lenses are drawn as a segmented control in one row,** visibly unlike the place navigation (the breadcrumb and the
  map).
- **The header's two groups shrink to the shelf link and "Open a file".** "Open a file" holds Analysis file,
  Conformance and Trace replay of a local file. These tools become one step deeper. That is accepted, because they
  serve a different job from browsing results.
- **Results reopens the last experiment, not just the last folder,** with a link back to the shelf. This is new:
  today it remembers only the folder. If that experiment is missing, Results opens the shelf and says why.

**Files.**
- `analytics/lib/context.js`: places and lenses replace `VIEWS`.
- The header in the ten `index.html` shells.
- Lens routing in `results.js`, `ensemble.js`, `run.js`, `accounting.js`, `versions.js`, `families.js` and
  `replay.js`.

### S2. The garden map and the miniature map (G1, G5)

**The Garden's default lens is a map,** not a table. Each family is a tile.

**Layout, by the experiment's design:**
- **One setting factor:** a list ordered by its value.
- **Two factors:** a grid, rows by one and columns by the other.
- **Three or more factors, or a design that isn't a full grid** (one factor at a time, a sampled design): small
  multiples, one grid per value of a chosen factor. The user can choose which two factors form the axes.
- **More than about 40 families:** rows collapse into groups with counts that open in place. Grouping is a disclosure
  within the Garden, not a new layer. The exact layouts are a P3 exit criterion.

**Each tile is a choice that shows its depth:** the family's name, the one distinguishing value (S3), and its run
count with a "›" when it can be entered. A status mark appears only when something needs attention, such as censored
runs.

**The miniature map sits in the context bar on Bed and Plant views.** It works like a fisheye view (Furnas 1986): the
current family in full, the rest as landmarks.
- At 320 px it shrinks to "family 12 of 48" plus a link to the map.
- Clicking a family jumps to it.
- A keyboard shortcut returns to the full map. It can be switched off or remapped, as WCAG 2.2 SC 2.1.4 (Character
  Key Shortcuts) requires.

**Keyboard and screen readers.** The tiles are a list of links in reading order. Arrow keys move across the grid with
a roving tab stop, and each tile's accessible name gives its row and column values.

**The table of families stays** as the map's table twin: the accessible equivalent, and the place for exact numbers.
It is part of the Map lens, not a lens of its own.

**Zoom transitions** from map to bed to plant keep the user oriented. Under `prefers-reduced-motion` they are replaced
by an instant change.

**Files.** A new `analytics/lib/garden.js` (the map and the miniature), built on `lib/charts.js`. Its colours must pass
the dataviz palette validator.

### S3. Tiles that carry just enough (G3, G5)

**A rule for every choosable item.** Each shows:
- what it is, in the user's words;
- the one fact that tells it apart from its neighbours (for a family, its setting values and the headline reporter's
  final mean; for a run, its seed and whether it was censored);
- what is inside it: a count or "›".

Everything else waits for details on demand: a tooltip on hover, or the page when opened. A tile with a sparkline is
adopted only if P2 (RQ2) supports it.

### S4. Garden 1-1: the introductory level (G6, G7)

**One concept, the family, in Hayashida's four steps.** The other terms are met along the way, not taught as
concepts. The steps use a purpose-made synthetic fixture, "First garden": two families of three runs each, exactly
one censored run, and a visible difference between the families.

| Step | What the user does | What they learn about families |
|---|---|---|
| 1. Introduce | On the map: "Each tile is a family: runs with the same settings. Open the one that ends higher." | A family is a group of runs |
| 2. Develop | In the Bed: "Each line is one run of this family. The band shows how much they vary." | A family is several runs, not one |
| 3. Twist | "One run in this family stopped early. Find it." It is marked. | A family can include an incomplete run, which is still counted and still shown |
| 4. Conclude | "Compare the two families." | Families are what the experiment compares |

**How the hints behave:**
- There is no modal tutorial and no manual. Each hint is one line beside the control it concerns, and it disappears
  once the action is done (G7).
- "Skip the introduction" is always visible. The choice is kept in `localStorage`, wrapped in try/catch, as a
  convenience only. That storage belongs to one browser at one address: a new browser, a different port or cleared
  storage brings the introduction back, one click from being skipped again. The app works the same without it.

**Files.**
- A fixture generated by `analytics/make_fixtures.py`, listed with its hash in `analytics/fixtures/index.json`, which
  `tests/check_data.mjs` checks.
- A small `analytics/lib/intro.js`.

### S5. Settings as a sentence (G8)

- **The sentence.** One family's controls (reporter, band, statistic, warm-up) become one editable sentence above the
  chart: "Showing the **mean** of **price**, with a **90% band**, after **step 10**." Each bold part is a button that
  opens its chooser.
- **The address carries every choice.** Today it carries the family, run, reporter, band, statistic, warm-up and
  reference (`docs_src/guides/analytics.md` §6). The path investigation's R8 adds the rest
  (`garden-research/path-investigation.md`).
- **The cost.** A change takes one more click, and hides the other options until opened. RQ5 measures whether the
  sentence reduces misreadings by enough to pay for that. If it doesn't, the reporter, the most-changed setting,
  stays a visible chooser.
- **Other pages.** The same pattern applies to Run accounting's filters and Compare's reference family.
- **One run and Replay seeds.** The controls that crowd their first screens (§4) are grouped behind their lens or a
  "more" disclosure, once P3 shows which are needed first.

### S6. The hub becomes a gate, not a menu (G1, G6)

- **First visit.** The hub offers one primary action, "Start with a small example", which opens Garden 1-1.
- **Two quieter links follow:** "Open your results", when the results server is running, and "Open a file".
- **Later visits.** "Open your results" becomes the primary action, and it reopens the last experiment (S1).
- **The glossary moves** into the places where each term is first used (G6).

### S7. Words: the garden stays in the design, not on the screen (recommendation)

**Recommendation:** keep the domain words on screen, namely experiment, family, run and reporter, which the hub's
glossary already defines (`analytics/index.html`). Use *shelf*, *garden*, *bed* and *plant* only in the design and in
this program.

- **The users are researchers,** and their words are experiment, family and run.
- **A second vocabulary would have to be learned** on top of the first.
- **The spatial cues carry the metaphor without the words:** the map, the miniature, the zoom and the landmarks.

This is §9 question 2.

## 7. What the program does not change

- **Research honesty.** The data contracts, statistics, release banners, "descriptive, not a test" labels and withheld
  Experiment 1 summaries stay as they are.
- **The results server** stays loopback-only, GET-only and allowlisted.
- **The address still carries the context,** so every view works when reloaded or linked.
- **Accessibility.** WCAG 2.2 AA stays the floor, including the table twin of every chart.

## 8. Keeping to the principles once adopted

- **Budgets in the e2e suite, counted from the hub.** The P0 inventory becomes assertions:
  - at most four choices from the hub to any run when several folders are registered (today: Results, folder,
    experiment, run; `analytics/tests/pages/depth.mjs`), three when one is. The proposed shelf lists experiments
    grouped by folder (S1), so its route (Results, experiment, family, run) drops the folder choice and adds the
    family;
  - at most two choices from a Garden to any of its runs;
  - a lens is a choice too, so a lens view (a run's replay, an experiment's accounting) may take one more choice than
    its place (decided 31 October with the task list, `garden-research/task-list.md`);
  - at most three lenses per place;
  - places, lenses and settings in separate regions, checked by role and landmark;
  - a ceiling on controls above the fold for each place, set from P3's prototype.

  Because they count from the hub, the budgets catch a new layer added anywhere.
- **Mutation checks for each budget,** in `analytics/tests/mutations.d/`. Each of these must be caught:
  - a fourth level;
  - a fourth lens;
  - a lens placed among the places;
  - a hint that never fades;
  - a shortcut that can't be switched off.
- **A UX audit at each phase exit,** by `@ux-designer` against the reference standard, with these principles added as
  finding categories.

## 9. Decisions (Jim, 31 October 2026)

1. **Research first.** P0–P2 come before the prototype: budgets in the suite, Jim's task list, then the card sort,
   tree test and first-click test as design reviews.
2. **Domain words only on screen** (S7). Garden, bed and plant stay design ideas.
3. **Jim is the only participant before delivery.** Kevin and John give feedback in round 2, after delivery. Public
   users are invited to give feedback when baseAgent is made public (round 3, §5.2).
4. **Replace.** The new design replaces today's pages at P6, before delivery.
5. **The iPod remark stays a hypothesis** (§1.1); no source is added.
6. **Garden 1-1 is built in P5** and first tested by Kevin and John in round 2, then by public users in round 3.

## 10. Limits

- **The design sources are anecdotal.** Designer interviews describe intentions, not measured effects. They are used
  for hypotheses; the HCI and learning literature provides the evidence.
- **Old evidence, different settings.** The menu-depth studies (1981–1998) used menus and web pages, not analytics
  applications. They justify the hypothesis, not the conclusion.
- **Extrapolations.** Applying expertise reversal to software hints, and reasoning about novices' reading cost (§2.1),
  go beyond what the cited studies tested.
- **The baseline measures clutter, not comprehension.** §5 measures comprehension.
- **Formative rounds find problems; they do not estimate effect sizes.**

## Audit record

v1 → v2, 31 October 2026.

**Adversarial review (14 findings), all accepted:**
- **The depth evidence was restated.** Two levels did best, and a three-level structure was slowest in Larson and
  Czerwinski (1998). G2 now asks for two choices from the Garden.
- **Hick's law is limited to practised choices.**
- **Two quotations were narrowed.** The Goomba quote now covers only the enemy. Kishōtenketsu now carries one concept
  through S4.
- **Overstated sources were corrected:** the expertise-reversal extrapolation is marked, Cockburn et al. and Carroll
  and Carrithers are no longer overstated, "fish tanks" is attributed to Gee 2005, and Porter's caveat is in the
  Summary.
- **Depth is now counted from the hub,** folder included.
- **The lenses moved to the places whose data they read:** Compare to the Garden, Replay seeds to the Bed, Versions to
  the shelf.
- **New specifications:** map layouts for three or more factors and for over 40 families (a P3 exit), the table twin
  folded into the Map lens, and the keyboard model and shortcut rule.
- **Methods changed:**
  - added task interviews and an open card sort;
  - sketch maps are coded openly;
  - delayed retrieval replaces the tree test for RQ6;
  - RQ4 is formative;
  - outside experts were added (later replaced by Jim's three rounds, §5.2);
  - the Single Ease Question replaced NASA-TLX.
- **New caveats:** the limits of `localStorage`, the cost of moving tools one step deeper, and the cost of the
  sentence controls in clicks.

**Operator correction (31 October):** Jim is wholly responsible for this development; Kevin and John receive the
finished product and give input only afterward. §5.2, §5.3 and §9 were revised, and P7 (delivery) added.

**Decisions (31 October):** §9 records Jim's answers. §5.2 became three rounds and §5.4 was adjusted to match (P4–P8).

**Conflict audit (9 findings), all accepted:**
- **Depth from the hub corrected** to three choices, via the runs table.
- **The header is grouped,** under labels that are visually weak.
- **Results remembers the folder, not the experiment.** S1 now proposes remembering the experiment.
- **Replay seeds is scoped to a family.**
- **Citations of "06 §12"** for the breadcrumb, the address and the glossary now point to the guide and the hub.
- **Levy and Isaacson are no longer cited** as sources.
- **The plan path is marked as being in the main checkout.**
- **STATUS.md has a row for 07.**
- **The fixture-hash wording is corrected.**

The Iwata Asks year is inferred from the game's 2009 release, as its `.bib` note says.

## References

> Each entry is on a single line and ends with its source link (URL or DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Carroll, John M., and Caroline Carrithers. 1984. "Training Wheels in a User Interface." *Communications of the ACM* 27 (8): 800–806. https://doi.org/10.1145/358198.358218.

Cockburn, Andy, Amy Karlson, and Benjamin B. Bederson. 2009. "A Review of Overview+Detail, Zooming, and Focus+Context Interfaces." *ACM Computing Surveys* 41 (1): 1–31. https://doi.org/10.1145/1456650.1456652.

Furnas, George W. 1986. "Generalized Fisheye Views." In *Proceedings of the SIGCHI Conference on Human Factors in Computing Systems (CHI '86)*, 16–23. ACM. https://doi.org/10.1145/22627.22342.

Gee, James Paul. 2003. "What Video Games Have to Teach Us about Learning and Literacy." *Computers in Entertainment* 1 (1). https://doi.org/10.1145/950566.950595.

Gee, James Paul. 2005. "Learning by Design: Good Video Games as Learning Machines." *E-Learning and Digital Media* 2 (1): 5–16. https://doi.org/10.2304/elea.2005.2.1.5.

Heer, Jeffrey, and Ben Shneiderman. 2012. "Interactive Dynamics for Visual Analysis." *Communications of the ACM* 55 (4): 45–54. https://doi.org/10.1145/2133806.2133821.

Hick, W. E. 1952. "On the Rate of Gain of Information." *Quarterly Journal of Experimental Psychology* 4 (1): 11–26. https://doi.org/10.1080/17470215208416600.

Iwata, Satoru, Takashi Tezuka, and Toshihiko Nakago. 2009 (year inferred). "Iwata Asks: New Super Mario Bros. Wii, Volume 2, Part 5: Applying a Single Idea to Both Land and Sky." Nintendo. https://www.nintendo.com/en-gb/Iwata-Asks/Iwata-Asks-New-Super-Mario-Bros-Wii/Volume-2/5-Applying-A-Single-Idea-To-Both-Land-And-Sky/5-Applying-A-Single-Idea-To-Both-Land-And-Sky-233080.html.

Kalyuga, Slava, Paul Ayres, Paul Chandler, and John Sweller. 2003. "The Expertise Reversal Effect." *Educational Psychologist* 38 (1): 23–31. https://doi.org/10.1207/S15326985EP3801_4.

Kerr, Chris. 2015. "How Miyamoto Built Super Mario Bros.' Legendary World 1-1." *Game Developer*, September 8, 2015. https://www.gamedeveloper.com/design/how-miyamoto-built-i-super-mario-bros-i-legendary-world-1-1.

Kiger, John I. 1984. "The Depth/Breadth Trade-off in the Design of Menu-Driven User Interfaces." *International Journal of Man-Machine Studies* 20 (2): 201–13. https://doi.org/10.1016/S0020-7373(84)80018-8.

Larson, Kevin, and Mary Czerwinski. 1998. "Web Page Design: Implications of Memory, Structure and Scent for Information Retrieval." In *Proceedings of the SIGCHI Conference on Human Factors in Computing Systems (CHI '98)*, 25–32. ACM. https://doi.org/10.1145/274644.274649.

Lynch, Kevin. 1960. *The Image of the City*. Cambridge, MA: MIT Press. https://openlibrary.org/works/OL4477193W.

Miller, Dwight P. 1981. "The Depth/Breadth Tradeoff in Hierarchical Computer Menus." *Proceedings of the Human Factors Society Annual Meeting* 25 (1): 296–300. https://doi.org/10.1177/107118138102500179.

Nutt, Christian. 2012. "The Secret to Mario Level Design." *Game Developer*, April 13, 2012. https://www.gamedeveloper.com/design/the-secret-to-i-mario-i-level-design.

Parkin, Simon. 2017. "The Dazzling Reinvention of Zelda." *The New Yorker*, March 8, 2017. https://www.newyorker.com/tech/elements/the-dazzling-reinvention-of-zelda.

Pirolli, Peter, and Stuart Card. 1999. "Information Foraging." *Psychological Review* 106 (4): 643–75. https://doi.org/10.1037/0033-295X.106.4.643.

Porter, Joshua. 2003. "Testing the Three-Click Rule." User Interface Engineering, April 16, 2003. https://articles.centercentre.com/?p=17.

Robinson, Martin. 2015. "Video: Miyamoto on How Nintendo Made Mario's Most Iconic Level." *Eurogamer*, September 7, 2015. https://www.eurogamer.net/video-miyamoto-on-how-nintendo-made-marios-most-iconic-level.

Sauro, Jeff, and Joseph S. Dumas. 2009. "Comparison of Three One-Question, Post-Task Usability Questionnaires." In *Proceedings of the SIGCHI Conference on Human Factors in Computing Systems (CHI '09)*, 1599–1608. ACM. https://doi.org/10.1145/1518701.1518946.

Segel, Edward, and Jeffrey Heer. 2010. "Narrative Visualization: Telling Stories with Data." *IEEE Transactions on Visualization and Computer Graphics* 16 (6): 1139–48. https://doi.org/10.1109/TVCG.2010.179.

Shneiderman, Ben. 1996. "The Eyes Have It: A Task by Data Type Taxonomy for Information Visualizations." In *Proceedings 1996 IEEE Symposium on Visual Languages*, 336–43. IEEE. https://doi.org/10.1109/VL.1996.545307.

Sweller, John. 1988. "Cognitive Load During Problem Solving: Effects on Learning." *Cognitive Science* 12 (2): 257–85. https://doi.org/10.1207/s15516709cog1202_4.

Wood, David, Jerome S. Bruner, and Gail Ross. 1976. "The Role of Tutoring in Problem Solving." *Journal of Child Psychology and Psychiatry* 17 (2): 89–100. https://doi.org/10.1111/j.1469-7610.1976.tb00381.x.
