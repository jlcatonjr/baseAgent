**Subject:** Your nine questions, plus the Mesa paragraph: answers, with text for each

Kevin,

Thanks for these. I had Claude check each one against the records: the prompt code, the run records, the analysis
package and our decision files. Your note that Mesa and Mesa-LLM still need references led me to have it read Mesa-LLM's
source too. That changes the introduction's Mesa paragraph more than a reference would (item 10 below).

Everything is in `Projects/AgenticCapital/integration/kevin-nine-questions-2026-12-01/`:

- `REPORT.md`: the evidence for each answer;
- `MESA-REVIEW.md`: the source review;
- `AUDIT.md`: an independent check of the report and what it corrected.

One caveat: we worked from the copy of your draft I have from 30 November, which predates some of the sentences you
quote. So please check items 1, 2, 3 and 8 against your current text.

**1. The maximize instruction.** Both are right.

- Every agent's prompt says "Your goal is to maximize your own earnings this period."
- Jev's requests carried that same prompt, plus a separate instruction field, which Jev's decisions interface takes:
  "Choose the option that maximizes your own earnings this period, given the rules above."
- So §5 is correct as it stands. For §3.2 I'd suggest: "Besides the goal stated in every prompt, Jev's decisions
  interface takes a separate instruction, so each request to Jev carried one more: to choose the option that
  maximizes its own earnings this period, given the rules above."

**2. The reversed-menu check.** All five were checked. Jev's and Luna's choices did change, so "unchanged" isn't
right; they just weren't flagged. "Same order" is how often an agent chose the same price on a repeat ask.

| Agent | Same order | Reversed | Flagged |
|---|---|---|---|
| GPT-4o-mini | 0.61 | 0.28 | yes |
| Gemma | 0.80 | 0.54 | yes |
| Gemini | 0.80 | 0.53 | yes |
| Luna | 0.60 | 0.42 | no (p = 0.078) |
| Jev | 0.94 | 0.86 | no |

- **What "less" means.** Luna's *drop* is smaller than the flagged three's, but it starts low: it often picks a
  different price even when asked the same question twice.
- **Consequences.** Whether an agent traded, posted a quote or did nothing changed much less. Only Gemma was flagged on
  that.
- **Suggested text:** "We asked each agent the same 50 states twice with the menu in its usual order and once reversed.
  Reversing the order changed the price that GPT-4o-mini, Gemma and Gemini chose by enough to meet our registered flag.
  It also changed Jev's and Luna's choices, by less, and not enough to be flagged. Whether an agent traded, posted a
  quote or did nothing changed much less; only Gemma was flagged on that."
- **One more sentence.** Please also check that §5's "There was only one menu order of the prices" is gone, as we
  agreed on 30 November. It conflicts with this check.

**3. Jev's provider.** Please change it back to "TypeSafe."

- **All five went through OpenRouter, not just Jev.** The Provider column names the upstream provider for the other
  four (OpenAI, DeepInfra, Google Vertex), so "OpenRouter" in Jev's row alone would mix two kinds of entry.
- **Temperature.** For Jev I'd use "Not applicable" rather than "None recorded": its decisions interface accepts no
  sampling settings, and our code refuses to send any. Nothing was lost.
- **Suggested note:** "All agents were reached through OpenRouter. Requests for the four chat agents were pinned to the
  provider shown, with no fallback; Jev's went to its only endpoint, TypeSafe's. Jev's decisions interface accepts no
  sampling settings, so no temperature could be set."
- **§3.2.** If it names Jev alone as reached through OpenRouter, it implies the others weren't. It should say all five
  were, or leave routing to the table note.

**4. Table 7.** Yes, the 2.3 row is the Gjerstad–Dickhaut trader: 2.33 over 1,000 runs, the same in all five benchmark
blocks (v15 to v22). The 11.8 for zero-intelligence traders checks out too, and the caption matches how the measure is computed. The
appendix tables call it "GD", which A.5 defines. I'd add "GD = Gjerstad–Dickhaut trader (Appendix A.5)" to the note of
each appendix table that shows it.

**5. Luna.** No, the record doesn't support "Luna may rely more on reasoning," and I'd cut it.

- **Why.** Every Luna run had reasoning effort "none." No study run had it on, so nothing compares the two. Your 26
  October check shows that Luna reasons readily when allowed to, but not that its trading would differ.
- **A second sentence in the same paragraph needs a fix.** It says we added Luna because "those four exhibited errors
  we were not sure a more recent model would replicate."
  - Your proposal of 26 October gives the reasons as "the model's currency and this format check, not those results."
    Our admission record of 3 November repeats it.
  - Your §3.4 fits that: "We added Luna late because we wanted to see how a more recent model would perform."
  - Since we disclose that Luna was added after the first results, the stated reason should match the one we recorded
    beforehand.
- **Suggested text:** "We ran Luna with reasoning off, as we did Gemma and Gemini. We added it because it is a current
  model that answers in the required format with reasoning off; we chose it after seeing the first four agents'
  results, but not because of them. Our results do not show how Luna behaves with reasoning on."

**6. Data and code.** Yes, we should say what we'll release, but only what we're sure of.

- The specification, frozen plans and analysis output are ours to release.
- The journals contain the models' reply text, and I want to check the providers' terms before promising those.
- **Suggested text:** "On publication we will release the specification, the frozen plans and the analysis output.
  We will release the run journals as far as the model providers' terms allow."

**7. Cliff and Bruten.** Yes, HPL-97-91 §5 is the source I intend.

- **Why that report.** It's the version we verified, and it is also our source for the learning traders (§§6.1–6.2 and
  Appendix A.4.2), so one citation covers both.
- **HPL-97-141.** We haven't read it, so I'd rather not add it.
- **One gap.** Our check placed the result in §5 from the report's table of contents, not from reading §5 itself.
  Someone should read those pages against our sentence before we submit.

**8. Appendix table numbers.** If the two tables are in an appendix, I'd number them by that appendix: D1 and D2 if
they're in Appendix D, and A1 and A2 only if they're in A. That keeps their numbers fixed when main-text tables move.
If they stay in the main sequence, number them by first mention, which means swapping 8 and 9.

**9. The harness.**

- **Definition: Option 1, as your glossary recommends.** The paper's point is that where a rule sits varies by agent,
  so it needs one word for the rule and another for what imposes it.
  - You do call the distinction thin, and "the second needs the harness" reads, on its own, as if the harness were the
    rule.
  - If you agree, "the second needs the harness to impose it" would make that sentence match Option 1.
- **Term changes.** All fine, including cutting "In Experiment 1." Thank you for catching "model object."
- **The cut paragraph.** Yes, as a footnote, but in the present tense; the features it described already exist.
  Something like: "Our experiments used early versions of baseAgent (Appendix A.11). The framework also has an Endo.js
  core and WebAssembly builds, and version 1.2.0 adds an experimental script mode, in which an LLM agent is given the
  decision rule its coded counterpart runs."
  - It's "Endo.js", not "ENDO.js".
  - We ran none of these features in this paper's experiments; the footnote says so by pointing to A.11.
- **Two fixes to my own §3.3.** Item 10 holds Mesa-LLM to the standard of saying only what its code shows, so I've
  held my text to it too. Against Experiment 1's code, two phrases say more than it does:
  - **"Securely provide inputs only through the views granted to each agent."** The grants are real, but in Python
    they're a design discipline, not an enforced boundary, as our own code notes. Please drop "securely." If you want
    the point made, add: "In Python these grants are a design discipline rather than an enforced boundary; what
    confines the model here is that its reply can only select from the menu."
  - **"Who has only read access to the simulation's states."** The trader also holds a market handle and submits the
    quote the model chose. It's the model that has no access. Suggested: "The trader sees the market only through its
    own views and can submit only the option chosen; the model itself has no access to the simulation."

**10. The Mesa paragraph in the introduction.** Claude read Mesa-LLM's source for our four sentences about it: the
latest release, 0.3.2, and the development branch.

**What holds.**

- Mesa-LLM does build on Mesa.
- A Mesa agent does hold a reference to the whole simulation.

**What doesn't.**

- **"If malicious code is injected."** Mesa-LLM never runs an LLM's reply as code. Tool arguments are parsed as data and
  filtered. And if malicious code did run inside the simulation, it could reach everything under our Python core too,
  so that clause doesn't separate the frameworks.
- **"A path of escape."** This overstates it: the LLM can't leave the set of tools it's offered.

**The real difference is about default authority: what an LLM's reply can make happen.** In the current release
(0.3.2), the pathway runs like this:

1. **Text reaches the LLM's prompt.** Each turn, an LLM agent's prompt is built from its memory, its recent messages
   and its observation of the agents around it.
2. **The LLM's reply picks tools.** The reply names one or more tools and supplies their arguments. Mesa-LLM checks
   that each tool is registered and passes the arguments as data. Nothing in the reply runs as code.
3. **The tool runs with the agent's authority.** Every built-in tool, and any tool the modeller writes that asks for
   it, is handed the agent object. Through `agent.model`, that object reaches the whole simulation. So a tool's reach
   is limited only by what its code does, not by a grant.
4. **By default, every LLM agent holds the built-ins.** Importing the package registers them, and each agent is
   offered all of them unless the modeller narrows the list:
   - `move_one_step`;
   - `teleport_to_location`, which moves the agent to any location in the space, whatever the model's own movement
     rules;
   - `speak_to`, which writes a message into the memory of any agent in the model, chosen by id, at any distance.
5. **The text spreads.** A message written with `speak_to` appears in the recipient's prompt on its next turn
   (step 1). If the recipient is an LLM agent, that text can steer its own tool choices.

So misleading *text*, not code, is what this pathway carries. It can start in one model's own errors or adversarial
behaviour, and pass from one LLM agent to another.

**What the default pathway can't do.**

- The built-in tools change only the calling agent's own position and other agents' memories. They don't remove
  agents, change payoffs or alter other agents beyond their memory.
- Wider reach needs a tool the modeller writes. But because tools can be handed the agent, nothing in the framework
  limits such a tool to what its purpose needs.

That is the kind of problem baseAgent is built around: authority given by default and not narrowed to the task. To be
fair to them, their development version makes tools and actions opt-in, though that isn't released yet. A granted tool
can still be handed the whole simulation, and a granted `speak_to` still reaches any agent.

I'd replace the four sentences with:

> Mesa-LLM (Mesa Team 2026) adds LLM agents to Mesa (ter Hoeven et al. 2025). A Mesa agent holds a reference to the
> whole simulation, and any tool its LLM calls can be handed that agent. In Mesa-LLM's current release, every LLM agent
> is offered built-in tools by default, including tools that move it anywhere in space and that write messages into
> any other agent's memory, and so into that agent's next prompt. The LLM runs no code of its own, but its replies
> choose which tools run and with what arguments. So text that misleads one LLM agent, including text written by
> another, can move that agent anywhere and carry the text on to other agents' prompts; and any tool the modeller adds
> can be handed the agent, and through it the whole simulation. baseAgent starts from the other end: by design,
> an agent has no reference to the simulation and holds only the capabilities granted to it. In our experiments, a model's
> reply could do one thing only: choose one option from a menu the harness computed.

I'd add this footnote, so the comparison doesn't date:

> We describe Mesa-LLM 0.3.2, its latest release when we wrote. Its development version makes tools and actions
> opt-in, with none granted by default. A tool granted to an agent can still be handed the agent, and through it the
> simulation.

**References.**

- **Mesa:** ter Hoeven et al. (2025), "Mesa 3: Agent-Based Modeling with Python in 2025," *Journal of Open Source
  Software* 10 (107): 7668. This is the citation Mesa asks for.
- **Mesa-LLM:** there's no paper, so I'd cite the software at version 0.3.2.

If you want it shorter, the minimum is to cut "if malicious code is injected," change "path of escape" to "the tools
an LLM calls can be handed the whole simulation," and keep the footnote.

Jim
