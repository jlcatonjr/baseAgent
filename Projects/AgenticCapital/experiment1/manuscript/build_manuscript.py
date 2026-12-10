#!/usr/bin/env python3
"""Construct and compile the revised manuscript editions via `manuscript_pipeline`.

Pipeline steps executed:
  1. Compile all external tables (1–9), bibliography (42 entries), interactive explorer
     JSON, standalone vector PDF figures, and web CSS/JS modules into `dist/`.
  2. Emit the canonical interactive HTML edition (`dist/StatelessAITraders.html`) with
     zero hardcoded tables, figures, or bibliography items.
  3. Convert `HTML -> LaTeX` (`dist/StatelessAITraders.tex`) and compile `LaTeX -> PDF`
     (`dist/StatelessAITraders.pdf`) via `xelatex`.
  4. Verify reverse conversion `LaTeX -> HTML` (`dist/StatelessAITraders.roundtrip.html`)
     and check strict AST isomorphism (`IR(HTML) == IR(LaTeX)`).
"""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from manuscript_pipeline import (  # noqa: E402
    AssetCompiler,
    CodeSpan,
    Document,
    DocumentMetadata,
    FootnoteDef,
    FootnoteRefSpan,
    ImportedAssetBlock,
    ParagraphBlock,
    SectionNode,
    SubheadingBlock,
    TextSpan,
    build_pdf_from_html,
    html_to_ir,
    ir_to_html,
    latex_to_ir,
    validate_html_no_hardcoded_assets,
    validate_latex_no_hardcoded_assets,
)


def p(*parts) -> ParagraphBlock:
    inlines = tuple(TextSpan(x) if isinstance(x, str) else x for x in parts)
    return ParagraphBlock(inlines=inlines, numbered=True)


def table_ref(n: int) -> ImportedAssetBlock:
    tid = f"table{n}"
    return ImportedAssetBlock(
        asset_type="table",
        asset_id=tid,
        html_src=f"tables/{tid}.html",
        latex_src=f"tables/{tid}.tex",
    )


def build_document() -> Document:
    metadata = DocumentMetadata(
        title="Stateless AI Traders in a Continuous Double Auction",
        subtitle="A Study of Agentic Markets and Agentic Institutions",
        authors="James Caton, John Schuler, Kevin Vallier",
        date_note="Main-text draft, 1 December 2026",
        pdf_filename="StatelessAITraders.pdf",
        working_paper_notice=(
            "This is a working paper. Do not cite or share without permission of the authors."
        ),
    )

    abstract_blocks = (
        ParagraphBlock(
            numbered=False,
            inlines=(
                TextSpan(
                    "Economists know little about how AI agents form prices. Yet developers are releasing "
                    "millions of agents to engage in various forms of exchange across the web. To study these "
                    "new agentic markets, we need some basis for modeling their behavior. We propose a harness "
                    "that lets us compare AI agents’ behavior with that of zero-intelligence traders under the "
                    "same conditions. We start from them because they make clear that institutional rules "
                    "determine much of market behavior. One of our core questions is whether rules similarly "
                    "determine AI agent behavior. Most of the rationality in zero-intelligence traders’ markets "
                    "comes from the no-loss rule (Gode and Sunder 1993). We thus conduct an experiment with our "
                    "harness: 2,983 runs with five agents, four built on large language models and one, Jev, on "
                    "a decision model. Without the no-loss rule, these agentic markets have variable efficiency, "
                    "ranging from about 8% to 92%. The rules narrow the range. For each period in a symmetric "
                    "market, all five agents come within about six points of the efficiency of the "
                    "zero-intelligence traders. Three are still materially less efficient. Even so, the five do "
                    "not trade in the same fashion. Take, for instance, a lopsided market, one defined by steep "
                    "demand but flat supply. In that case, zero-intelligence traders miss the competitive price "
                    "by about twelve units, but two of the five agents miss it by less than five. By contrast, "
                    "in a steep market, many traders barely miss profitable trades, while four of the five "
                    "agents fall short of the benchmark by three to ten points. Our aim here is not to have the "
                    "final word on agentic price formation. Rather, we provide a proof of concept for a new way "
                    "to study how agentic markets operate."
                ),
            ),
        ),
    )

    sec1 = SectionNode(
        section_id="Introduction",
        heading="1. Introduction",
        blocks=(
            p(
                "Economists know very little about how AI agents form prices. Yet developers are releasing "
                "millions of agents to engage in various forms of exchange across the web, all at once. "
                "Economists urgently need to know how these agents behave in exchange. But we cannot just "
                "compare them with humans. To study these agentic markets, we need a benchmark for comparison. "
                "The human case is difficult, but economists have been running simulations of simple agent "
                "markets for decades. Can we learn anything about agentic markets from comparisons with "
                "simpler agent types?"
            ),
            p(
                "Here is what we propose: start from zero-intelligence traders. Gode and Sunder (1993) showed "
                "that they can reach high efficiency once a no-loss rule bars them from trading at a loss. "
                "Their classic results separated a market’s efficiency from the sophistication of its traders. "
                "A very useful thing to know about AI agents is whether the same holds for them. We will learn "
                "a great deal by understanding how much the model matters versus how much the market’s rules "
                "matter. That will help us figure out how much the internal structure of a model matters for a "
                "market’s efficiency. Along these lines, we make two contributions."
            ),
            p(
                "First, we have a new methodology that comes through a harness. It allows direct comparison of "
                "zero-intelligence traders and AI agents, that is, agents built on large language models. One "
                "of ours, Jev, uses a decision model instead. With it, we can perform precise experiments "
                "through dual simulations, in which we run the same markets with different types of trader."
            ),
            p(
                "Second, we report the results of our experiments. Without structured rules like the no-loss "
                "rule and a prompt showing the order book, we see tremendous heterogeneity among the agents. "
                "But with these rules in place, the population’s efficiency approaches that of "
                "zero-intelligence traders. Let us expand on each contribution."
            ),
            p(
                "We employ a harness derived from the baseAgent framework (Caton 2026), which provides "
                "templated features for constructing agent-based models that integrate LLM agents. Whereas "
                "Mesa-LLM (Mesa Team 2026) integrates LLMs within Mesa’s existing agent-based framework "
                "(Masad and Kazil 2015; Kazil, Masad, and Crooks 2020; ter Hoeven et al. 2025), baseAgent "
                "leads with required capabilities. While both frameworks allow the ",
                CodeSpan("Model"),
                " object to step its agents using ",
                CodeSpan("model.agents"),
                ", each of Mesa’s agents can access the ",
                CodeSpan("Model"),
                " object, so the tools an LLM calls can be handed the whole simulation.",
                FootnoteRefSpan("1"),
            ),
            p(
                "Our second contribution is an experiment within that harness. It extends the Gode and Sunder "
                "results of some 30 years ago to AI agents. We deploy three markets. A symmetric market "
                "balances supply and demand. In a steep market, many traders barely miss profitable trades. "
                "A lopsided market, by contrast, is defined by steep demand but flat supply. At each turn, an "
                "agent receives a prompt and outputs a price from a menu. The standard prompt includes the "
                "order book, which gives the best bid and best ask, and what each option does. The reduced "
                "prompt gives less information: no book, just what each option earns if it trades."
            ),
            p(
                "We find that, when we lift the no-loss rule or give the agents less information, the agents’ "
                "markets range from about 7% to about 92% efficiency. But with the no-loss rule and the "
                "standard prompt, the range narrows. In the symmetric market, all five agents come within "
                "about six points of zero-intelligence traders’ efficiency. So in this market, under these "
                "rules, we can expect fairly efficient outcomes from these agents, even when they trade "
                "differently. Three of the five market simulations operate less efficiently than "
                "zero-intelligence traders. In the steep market, though, four of the five agents fall short "
                "by three to ten points. The agents also do something zero-intelligence traders do not. In "
                "the lopsided market, zero-intelligence traders miss the competitive price by about twelve "
                "price units. Two of the five agents miss it by less than five."
            ),
            p(
                "The agents do not trade alike. Two trade like a greedy order-taker, which takes any "
                "profitable standing offer but otherwise quotes at random. One trades like a zero-intelligence "
                "trader. Yet under these rules, their efficiencies differ by at most seven points. The "
                "insights of institutional economics therefore seem to apply to these agents, perhaps with "
                "more force. After all, the rules can sit inside an agent as well as outside it, as the next "
                "paragraph shows."
            ),
            p(
                "For humans, part of the chooser seems, at least intuitively, to stay fixed whatever the "
                "institutions. For agents, that may not be true at all. We see no point in distinguishing "
                "sharply between the model’s own parameters and the harness within which it operates. Take "
                "the no-loss rule. Without it, one agent’s markets lose fewer than four points of efficiency, "
                "and another’s lose more than eighty. The first agent keeps the rule on its own. The second "
                "needs the harness to enforce the rule; without it, the agent loses money on more than half "
                "of its trades. That is, the agent-institution distinction is not as sharp as the distinction "
                "between humans and institutions. In a sense, agentic markets are institutions all the way "
                "down, with the distinction that, whereas institutions anchor and constrain agent action, "
                "agent rules are action-generating via a roundabout process of optimization. A rule or an "
                "institution belongs to an agent only when it is de facto encoded in the interaction of "
                "inputs with LLM weights. Some rules may manifest more readily as agent responses, whereas "
                "others may require specific prompting or explicit instruction to manifest. Comparison 6 "
                "(section 3.6) is our test of this. Gemma passes it, GPT-4o-mini does not, and for the other "
                "three we cannot say. We do not mean to read too much into that slogan, but it illustrates "
                "the differences and similarities between agentic and human markets."
            ),
            p(
                "This paper focuses on stateless traders. They have no memory, so every turn starts from "
                "scratch. In future work, we will turn to strategic traders and, ultimately, to replicative "
                "markets. These are a new form of agentic market that we expect to emerge in the coming "
                "years. In such markets, agents can replicate to jostle or affect market prices. That creates "
                "an endogenous give-and-take between price-taking and price-making. Our findings are limited, "
                "but we hope they provide the foundation for testing more general claims about agentic markets."
            ),
        ),
    )

    sec2 = SectionNode(
        section_id="LiteratureReview",
        heading="2. Literature review",
        blocks=(
            p(
                "Our question is whether rules, rather than the native intelligence of human or AI agents, "
                "can produce efficient market outcomes. In Vernon Smith’s terms, we are asking about "
                "ecological rationality. He defines it this way: “The behavior of an individual, a market, "
                "an institution, or other social system involving collectives of individuals is ecologically "
                "rational to the degree that it is adapted to the structure of its environment” (Smith 2008, "
                "36). Gode and Sunder (1993) put the idea in their subtitle: “Market as a Partial Substitute "
                "for Individual Rationality.” That is our approach, applied to AI agents. The market serves "
                "as a partial substitute for agentic rationality, steering the evolution of agent strategies "
                "and cognitive structures."
            ),
            p(
                "Three decades before Gode and Sunder, Nobel laureate Vernon Smith ran double auctions with "
                "human traders. Prices converged to near the competitive price (Smith 1962). No one had shown "
                "this before. Smith took ordinary, limited people and put them under structured rules. Through "
                "repeated interaction, their behavior converged upon that expected from neoclassical rational "
                "agents. Smith split the 2002 Nobel Prize with Daniel Kahneman. Kahneman identified rational "
                "defects in people: some are useful heuristics, and others are biases (Kahneman 2003). Smith "
                "found that, under the right set of rules, market outcomes become rational over time even when "
                "individual choices are not (Smith 1991). In the 1980s, he treated markets as ways of "
                "economizing on information (Smith 1982a). Rather than focusing on optimization within each "
                "agent, he looks to reasoning embedded in institutions (Smith 2003). Can AI agents meet the "
                "conditions for ecologically rational outcomes? We are interested, then, in seeing whether "
                "agents, like humans, find prices better than zero-intelligence traders."
            ),
            p(
                "To expand on the original project, we understand institutions as rules that narrow what a "
                "trader can do, regardless of who enforces them. The enforcer may be an agent’s peers, "
                "trading partners, harness, prompt, or other features of the model. Rational agents submit to "
                "rules, namely, the pursuit of value often described as utility. Less abstractly, agents "
                "submit to particular rules, like the no-loss rule in our simulation and, as the prompt shows, "
                "not only to the auction’s rules. As a tautology, we treat this submission as attributing "
                "positive valuation to a specific rule or rules by the agent. In our case, the market "
                "institutions are those three components. In this, we follow Vernon Smith (1982b), who splits "
                "the market into an environment, an institution, and behavior. This maps directly onto our "
                "paper. The values and costs of the three markets are the environment. The auction, the "
                "no-loss rule, and the prompt are the institutions, and behavior manifests as the subjective "
                "integration of these factors."
            ),
            p(
                "Gode and Sunder (1993) take Smith’s idea to an extreme. They compared the behavior of human "
                "traders with that of random traders: simple agents, with and without the no-loss rule. That "
                "rule alone produced high market efficiency. So market competition not only substitutes for "
                "human rationality; according to the terms of the model, it can substitute for most of it "
                "(Alchian 1950; Becker 1962)."
            ),
            p(
                "Whether that rule belongs to the market or the trader is disputed. Gode and Sunder count it "
                "as the market’s. Gjerstad and Shachat (2007, 2021) treat it as individual rationality, and "
                "Sunder (2004) finds the two hard to distinguish. Our design lets us test the question for "
                "these agents. Yet Gode and Sunder leave something out. The rule approximates the efficient "
                "price by the end of each period. But zero-intelligence traders miss the competitive price if "
                "supply and demand are not symmetric (Cliff and Bruten 1997, sec. 5). For that reason, we test "
                "both zero-intelligence traders and AI agents in the lopsided market. We also test them in the "
                "steep market."
            ),
            p(
                "Our benchmarks for market efficiency come from computational auctions. These allow us to "
                "avoid attributing efficiency to native intelligence or cleverness. Rust, Miller, and Palmer "
                "(1994) ran a tournament of 30 trading programs across several environments. Gjerstad and "
                "Dickhaut (1998) model a trader that forms beliefs about which of its quotes will be accepted. "
                "Cliff and Bruten (1997) design traders that learn a profit margin from the quotes they see, "
                "and we deploy three variants of their rule. We also use a greedy order-taker, which takes any "
                "profitable standing offer but otherwise quotes at random. We recast the benchmarks according "
                "to our price grid and rules; we did not replicate them, but our purpose was the same."
            ),
            p(
                "We bring in North because institutional economists should care about what we find here. North "
                "defined institutions as the rules of the game (North 1990). Denzau and North (1994) argue "
                "that neoclassical rationality cannot explain economic coordination. Institutions that support "
                "economic activity are, at their core, shared cognitive structures. These simulations, and "
                "the agents they include, depend upon specific sets of cognitive structures that serve as "
                "analogs to human cognition, though we make no assertions concerning discrepancies between "
                "these human and machine forms. We take care to differentiate a strategy from an institution. "
                "A commonly held strategy or nexus of strategies may represent an institution. In either case, "
                "all strategies exercised in a market inherently integrate institutional context."
            ),
            p(
                "In an important sense, we adopt Herbert Simon’s scissors. For Simon, human rational behavior "
                "“is shaped by a scissors whose two blades are the structure of task environments and the "
                "computational capabilities of the actor” (Simon 1990, 7). We have the task environment, "
                "which is the auction, the no-loss rule, and the prompt. Then there are the model details, "
                "that is, the actor’s computational capability. With zero-intelligence traders, there is so "
                "little going on in the trader that the rules do everything. For humans, we have a distinctive "
                "notion of agency, built into the brain. For AI agents, the distinction between the harness "
                "and the parameters is thin when explaining behavior. Sometimes the rules are internal to the "
                "agent; sometimes they must be imposed. In the agent-based model, it can be difficult to "
                "disentangle the external rules binding the agent from rules guiding the agent. For example, "
                "in this experiment our agents cannot steal or engage in nefarious behavior. We take property "
                "for granted. But in later experiments, we will weaken this assumption in a manner where "
                "violations are defined in terms of security vulnerabilities. Gemma has its own no-loss rule "
                "and rarely departs from it, while GPT-4o-mini requires explicit enforcement of that same "
                "rule. For one agent, then, the rule must be externally enforced—enforced by the environment; "
                "for another, it is engrained in that agent’s cognitive structure. Whether manifesting as "
                "strategies, personal constitutions, or institutions, agentic markets are rules all the way "
                "down. This is an analytically attractive approach, but we caution the reader to critically "
                "receive the metaphor as it ignores the intractable analytical gap that appears in the various "
                "incompleteness proofs (Gödel 1931; Turing 1936; Church 1936; von Neumann 1966, 43, 53–57)."
            ),
            p(
                "We are not the first to study LLMs in economic simulations. The literature is recent. Horton "
                "(2023) studies LLM choices given certain endowments, information, and preferences. Aher, "
                "Arriaga, and Kalai (2023) study how effectively LLMs mimic human-subject studies and where "
                "they do not. Fish, Gonczarowski, and Shorrer (2024) study LLM pricing and collusion in "
                "oligopoly markets. Lopez-Lira (2025) studies LLM agents in a simulated stock market. Chen "
                "et al. (2023) explore whether LLMs have consistent revealed preferences and how framing "
                "changes them. Chen et al. are testing rationality inside each agent. That is the sort of "
                "rationality that Smith contrasts with the ecological kind. Most of these papers miss a "
                "possibility. The same features of institutions that make human rationality less important may "
                "have the same effect on LLM economic behavior. Much of the rationality may be embedded in the "
                "institution. If so, results from naked or isolated agent behavior will be less illuminating "
                "than people think. Other papers put LLM traders in markets. Jia and Yuan (2024) and Struski "
                "et al. (2026) run them in double auctions, and Agrawal et al. (2025) study collusion among "
                "LLM sellers in such auctions. Chupilkin (2026) gives the same LLM agents the same values and "
                "costs under five market institutions. He finds that outcomes differ sharply. To our "
                "knowledge, none compare LLM traders with zero-intelligence traders or turn the no-loss rule "
                "on and off. We also differ from Imas, Koh, and Legg (2026), who treat firm composition and "
                "scale as outcomes. We follow Smith and test outcomes as produced by rules. But our focus is "
                "narrower. We study markets populated by one agent at a time, against coded benchmarks, "
                "through a unique harness. That harness allows for more direct experimental comparisons. We "
                "use a simple auction with one unit per trader, and we do not compare agents with humans. For "
                "more on this design, see the harness subsection in section 3."
            ),
        ),
    )

    sec3 = SectionNode(
        section_id="Methods",
        heading="3. Methods",
        blocks=(
            SubheadingBlock("3.1 The market"),
            p(
                "Our market has 30 traders, 15 buyers and 15 sellers, engaged in a continuous double auction. "
                "The auction keeps only the best standing bid and the best standing ask. Trades occur when a "
                "new bid meets or beats the standing ask, or a new ask meets or undercuts the standing bid, at "
                "the standing quote’s price. Otherwise, new quotes replace the standing ones, but only if they "
                "improve upon them. A trade clears both standing quotes, and any remaining quotes expire at "
                "the end of a period. A period ends early if eight turns in a row pass without a trade and no "
                "quote is standing at the end of the last of them."
            ),
            p(
                "Regarding payoffs, buyers earn their value minus the price they pay, whereas sellers earn the "
                "price minus their cost. Each trader trades at most one unit per period. Prices range on a "
                "grid from 10 to 110 units in steps of 5. Runs are five periods of up to 20 turns, and traders "
                "move in a fresh random order per turn."
            ),
            p(
                "We deploy three markets. In the symmetric market, eight trades are efficient, and the "
                "competitive price is 59 to 61. In the steep market, however, only four trades are efficient, "
                "and many traders miss profitable trades. The lopsided market has twelve efficient trades, and "
                "its competitive price of 32 to 33 falls between two grid prices."
            ),
            p(
                "We define the no-loss rule as the condition under which each trader can quote only prices at "
                "which it will not lose. This rule is standard across the experiments, though we also run the "
                "symmetric market without it."
            ),
            table_ref(1),
            SubheadingBlock("3.2 The traders"),
            p(
                "Consider a buyer. What does it see each turn, and what does it output? In brief, it receives "
                "a prompt and outputs a menu price, that is, the price at which it will buy, given the "
                "information it has. The prompt includes the rules, whether the agent is a buyer or seller, "
                "its own value or cost, and the price menu, which ranges from low to high. It tells every "
                "agent that its goal is to maximize its own earnings this period. The standard prompt also "
                "includes the order book, which gives the best bid and best ask, and what each option does. An "
                "agent can trade now, set a new standing quote, or do nothing. We give the agents the reduced "
                "prompt in the symmetric market alone; it has no book, only what each option earns if a trade "
                "occurs. We take the book away to give the agent less information and see what the "
                "institutions do in its place. Notice that there is no memory, so every turn starts from "
                "scratch with a new prompt. The lack of memory is important. It prevents information from "
                "accumulating, allowing us to ask the same questions or measure the same behavior over and "
                "over again."
            ),
            p(
                "Table 2 gives the five agents and the benchmarks. Here is how we understand an agent: it is "
                "a model plus a provider, plus request settings. Four of the five are large language models. "
                "The fifth, Jev, is a decision model from TypeSafe (TypeSafe 2026; OpenRouter 2026). In "
                "response to a prompt, it generates only a choice and a probability for each option; it "
                "produces no text. That is the sense in which it is not a language model. Beyond the prompt, "
                "which states the same goal, all Jev is told is to maximize its earnings in this period. That "
                "Jev is not an LLM matters for two reasons. It suggests that our results may extend, to some "
                "extent, beyond language models to other types of agents. It also means our results should not "
                "be mistaken for results about LLMs in general."
            ),
            table_ref(2),
            SubheadingBlock("3.3 The harness"),
            p(
                "For the current experiments, we are interested in the ability of various models to follow "
                "the template that the agent references. We are also interested in the impact of AI agents on "
                "standard measures of performance like market efficiency. A significant service of baseAgent "
                "is to enumerate capabilities via grants to AI agents. Grants include, for example, agent "
                "access to and position in the market and access to the language model itself. baseAgent lets "
                "the user select the model, construct the prompt, and provide inputs only through the views "
                "granted to each agent. We allow AI agents to select only a single option from a menu of "
                "computed options. No agent output is executed. The prompt only integrates information that is "
                "available to the agent. The trader sees the market only through its own views and can submit "
                "only the chosen option; the model has no access to the simulation.",
                FootnoteRefSpan("2"),
            ),
            p(
                "The harness can determine the acceptable menu, or range, of response forms. In this "
                "manuscript’s experiments, the inability to provide a conformant response results in a failed "
                "turn for the agent. A user may instead architect an automated response in the case of "
                "failure. We record each model response in an append-only journal because a repeated query "
                "need not yield the same reply."
            ),
            SubheadingBlock("3.4 Procedure"),
            p(
                "We tested the agents before letting them trade to see how error-prone they were. Our "
                "procedure provided 240 fixed prompts. If an agent produces more than six unusable replies, "
                "we exclude the agent and record the failure. The pilot recorded 10 runs per setting, though "
                "we offer no analysis here, and the plan predated our main data collection. See Table 3. The "
                "2,983 runs contain 5,080,095 trading decisions. Of these, 4,177 replies could not be read as "
                "a menu choice. We added Luna late because we wanted to see how a more recent model would "
                "perform (section 5)."
            ),
            table_ref(3),
            SubheadingBlock("3.5 Measures"),
            p(
                "In a competitive market, as theory describes it, efficiency and the right price go together. "
                "The double auction can reveal erroneous behavior that such a market does not, because the "
                "institutions are different. It is simply a series of potential trades provided in random "
                "order, and one consequence is that two things can come apart: allocation and price. In the "
                "double auction, one can observe the right price and the right traders, or the wrong price "
                "and the wrong traders. One can also observe the right price and the wrong traders, or the "
                "wrong price and the right traders. We record what the agent or the benchmark does, to learn "
                "how much work the rules do in producing efficient outcomes through competitive prices. That "
                "is what the double auction reveals. The purpose of zero-intelligence traders is to strip "
                "traders of agency. Then, by comparing them with human or artificial agents, we can see what "
                "the rules do on their own."
            ),
            p(
                "Our most important measure is allocative efficiency, as it was for Smith and for Gode and "
                "Sunder. Efficient outcomes are the most economically rational results. Efficiency, as we "
                "define it, is the gains realized from the trade divided by the maximum possible gain. It is "
                "computed per period, and we average it over the run’s five periods. Efficiency could fall "
                "below zero, but only without the rule. Missing full efficiency tells us that some gains were "
                "lost, which is an indication, but not proof, of irrational trading."
            ),
            p(
                "The right price in these markets is the one that makes all market-clearing trades. We also "
                "measure price error: the average trading price, weighted by trades, versus the middle of the "
                "competitive range. So errors in opposite directions within a run cancel. The middle is 60 for "
                "symmetric, steep markets and 32.5 for lopsided markets."
            ),
            p(
                "Importantly, trades can be suboptimal: a buyer might value a good below its going price and "
                "still trade. An extramarginal trade is one by a trader who would sit out the efficient "
                "outcome. Both sides gain, but they use up a partner who would have made a better trade (Gode "
                "and Sunder 1997). The loss share is the share of trades in which a trader loses money. We "
                "count losing trades only when the rule is off, because the rule bars trading at a loss."
            ),
            SubheadingBlock("3.6 Analysis"),
            p(
                "We fixed eight comparisons per agent in advance, each against a benchmark or against the "
                "agent itself in another setting (Table 4). The descriptive averages have 95% intervals. "
                "Table 9 gives the verdicts on all 40 comparisons, with their estimates and intervals."
            ),
            table_ref(4),
        ),
    )

    sec4 = SectionNode(
        section_id="Results",
        heading="4. Results",
        blocks=(
            ImportedAssetBlock(
                asset_type="widget",
                asset_id="exp1-explorer",
                html_src="figures/exp1_explorer_data.json",
                latex_src="figures/exp1_explorer_data.json",
            ),
            SubheadingBlock("4.1 Removing the no-loss rule"),
            p(
                "Our most striking result is that, in the symmetric market, agent efficiency varies "
                "tremendously based on the no-loss rule. Without the rule, markets run from near collapse to "
                "nearly full market efficiency. Three of these agents lose fewer than five points, but "
                "GPT-4o-mini falls to about the level of unconstrained random traders (Table 5). It is a "
                "descriptive comparison, not one of the eight tested comparisons."
            ),
            p(
                "Now, who loses out in these exchanges? It is mostly sellers. GPT-4o-mini’s sellers lose "
                "money on 1,325 of the 1,911 trades they start, even though the prompt gives the consequence "
                "of each option. Jev’s sellers, though, never start a losing trade, out of 7,264. All 975 of "
                "Jev’s losing trades came when a buyer took a seller’s standing offer below cost. Note that "
                "the menus all run from low to high, so sellers’ losing prices come first, and dropping the "
                "rule lengthens the menu. We also asked the same question with the menu reversed (Appendix D). "
                "For all five agents, reversing the menu showed that choice is to some extent rank-dependent, "
                "although not entirely.",
                FootnoteRefSpan("3"),
                " So we cannot separate judgment from presentation here. Comparison 6, fixed in advance, asks "
                "whether an agent keeps its loss-making quotes and trades below 10% without the rule. We can "
                "show it only for Gemma. Gemini, Jev, and Luna make fewer loss-making quotes and trades than "
                "unconstrained random traders, but we cannot show that they stay below 10%. For GPT-4o-mini, "
                "we can show neither.",
            ),
            table_ref(5),
            SubheadingBlock("4.2 The reduced prompt"),
            p(
                "The information we give the agents also matters, but again by different amounts for different "
                "agents. Hence the heterogeneity in our results. Compared with the reduced prompt, the "
                "standard prompt increases Luna’s efficiency by 4.4 points and Gemma’s by 18.4. It increases "
                "Gemini’s by 26.7 points and Jev’s by 83.2. GPT-4o-mini is unaffected. With the reduced "
                "prompt, Jev’s market nearly dies. We see about half a trade per period and 6.9% efficiency. "
                "The buyers choose the lowest price on the menu, but the sellers ask for about 97. With "
                "GPT-4o-mini, we see equal efficiency but different shortfalls. It makes fewer trades with the "
                "reduced prompt, but more extramarginal ones with the standard prompt. Recall that the "
                "standard prompt adds the order book as well as each option’s consequence, and again, our "
                "design cannot separate them."
            ),
            SubheadingBlock("4.3 With the rules in place, market by market"),
            p(
                "With the rule and the standard prompt, the range narrows, but not to zero. The sort of market "
                "still matters. In the symmetric market, GPT-4o-mini, Jev, and Luna are materially less "
                "efficient than zero-intelligence traders, by 6.1, 5.1, and 6.1 points. Their prices are also "
                "materially further from the competitive midpoint, by 5.1, 11.5, and 4.5 price units, "
                "respectively. Gemma is equivalent on both measures. Gemini is equivalent on price, even "
                "though its efficiency is unresolved (−2.5 points). The steep market is different. Four agents "
                "are materially less efficient, from Gemini at 3.4 points to Luna at 10.2. Gemma is unresolved "
                "at +1.8 points. Gemma and Gemini are equivalent on price, Jev is materially worse, and we "
                "could not resolve GPT-4o-mini or Luna. Comparison 8 concerns the symmetric market. It asks "
                "whether an agent is more efficient than all five informed benchmarks. We could not show it "
                "for any of the five, but we did not size the study to show it."
            ),
            SubheadingBlock("4.4 How the agents trade"),
            p(
                "Similar market efficiency does not imply similar trading behavior (Table 6). The two GPT "
                "models, GPT-4o-mini and Luna, act like a greedy order-taker: about 9.3 trades per period, a "
                "third of them extramarginal, at about 89% efficiency. By contrast, Gemma trades much like a "
                "zero-intelligence trader: 8.3 trades per period, 15.9% of them extramarginal."
            ),
            p(
                "All five agents accept profitable offers more often than chance would, but this is not the "
                "same thing as realizing the market’s gains. Within each agent, runs that have more "
                "extramarginal trades will have lower efficiency (r = −0.78 to −0.86). The correlation "
                "evidence does not bear on whether the extramarginal trades cause the inefficiency. "
                "GPT-4o-mini had a shortfall of about 24.8 price units of gains per period, compared with "
                "zero-intelligence traders. Little of that is in untaken gains, which actually fall by 0.7; "
                "rather, it comes from completed trades worth less than the best available trades. Thus, there "
                "are two ways markets can lose efficiency. One is a failure to trade. The other is a "
                "suboptimal trade, which can either be positive but not maximal or, with the no-loss rule "
                "removed, negative."
            ),
            table_ref(6),
            SubheadingBlock("4.5 Finding the price in a lopsided market"),
            p(
                "Now let us consider the one case where several of the agents beat zero-intelligence traders: "
                "finding the price in a lopsided market. In a lopsided market, supply and demand are out of "
                "balance. In ours, twelve trades are efficient, and the competitive price, 32 to 33, falls "
                "between two prices on the grid. Here, zero-intelligence traders miss the competitive price "
                "by 11.8 units (Table 7). GPT-4o-mini misses by only 1.1, better than the Gjerstad–Dickhaut "
                "trader’s 2.3, and Luna misses by 4.2. Jev misses by 5.8, a result that holds on this grid "
                "only. Gemma misses by 8.0, but its gain over zero-intelligence traders falls below the "
                "5-unit margin. Gemini misses by 12.2, and that comparison is unresolved."
            ),
            p(
                "Zero-intelligence traders’ prices here sit well above the competitive midpoint. So the "
                "agents that put downward pressure on prices appear to be accurate here but inaccurate in the "
                "symmetric market. On a finer price grid, Jev’s gain shrinks below the margin. Gemini’s result "
                "goes the other way: it reverses. The results for GPT-4o-mini, Luna, and Gemma agree across "
                "the two grids."
            ),
            table_ref(7),
        ),
    )

    sec5 = SectionNode(
        section_id="Limitations",
        heading="5. What the results do and do not show",
        blocks=(
            p(
                "The first limitation of our findings is that our five agents are not a random sample of AI "
                "models, and Jev is distinctive in its behavior. So we did not pool them, and we did not test "
                "agents against each other. For similar reasons, we cannot rank them. There are no criteria "
                "by which to rank them without considerable controversy."
            ),
            p(
                "We put all our plans, along with their dates, in our repository, and we had no public "
                "preregistration. The dated private plans protect against wishful tampering, though not in "
                "every case; as noted, we did add Luna after we saw the results of the first four. It was not "
                "owing to those results that we added it. We added it because it is a current model, and it "
                "answered in the required format with its reasoning turned off. Luna’s own plan was "
                "established before its main runs. Still, we limited Luna by turning off its reasoning, as we "
                "did for Gemma and Gemini. We do not know how Luna acts with reasoning on, and this would be "
                "a fair complaint against our use of Luna."
            ),
            p(
                "Further limitations remain: the agents had no memory, so there was no opportunity to learn. "
                "Smith (1976) incentivized people to act on their assigned values by paying them in accordance "
                "with those values. The values and costs that we provided through our prompts are mere "
                "statements. A stated value is weaker evidence than a paid one because there could be cheap "
                "talk. That is, someone could state the value but not act on it. So agents that observe the "
                "no-loss rule might merely follow the prompt’s instructions to maximize their earnings. They "
                "might not be acting in submission to their values. If a prompt leads them to act in a manner "
                "contrary to values they would otherwise exhibit, then agent values may be transient. Further, "
                "we do not know why agents traded as they did, though the battery of simulations may shed "
                "light on the variety and consistency of behaviors, because we cannot infer decision rules "
                "from outcomes alone.",
                FootnoteRefSpan("4"),
            ),
        ),
    )

    sec6 = SectionNode(
        section_id="Conclusion",
        heading="6. Conclusion",
        blocks=(
            p(
                "Let us review our results. With the no-loss rule and the standard prompt, five different "
                "agents trade in the symmetric market. Their efficiency ranges from 89.2% to 95.8%, against "
                "95.2% for zero-intelligence traders. Three of the agents are materially less efficient. In "
                "the steep market, four of the five agents fall short of zero-intelligence traders’ efficiency "
                "by three to ten points. When we drop the no-loss rule, however, efficiency ranges widely, "
                "from 7.8% to 92.2% (Table 5). Dropping it costs one agent 3.4 points and another 81.4. The "
                "reduced prompt nearly destroys one market (6.9%), though it barely affects another."
            ),
            p(
                "However, similar market efficiency does not imply similar trading behavior. Two of our agents "
                "act like greedy order-takers, and a third trades much like a zero-intelligence trader. In "
                "the lopsided market, GPT-4o-mini and Luna beat zero-intelligence traders at finding the "
                "price. GPT-4o-mini even beats the Gjerstad–Dickhaut trader. The downward pressure they place "
                "on prices aids them here, but it hurts them in the symmetric market. That is why we report "
                "results agent by agent and do not assume that a result for one agent holds for another."
            ),
            p(
                "Beyond the findings, we offer an interpretation. We argue that Gode and Sunder’s insight "
                "extends to these agents, but with an important new point. Rules indeed do much of the work "
                "in achieving market efficiency. But how much work they do depends on the agent, in a way that "
                "may not hold for human beings. The no-loss rule, for instance, sits inside one agent but "
                "outside another. That illustrates that the boundary between agent and rule is a design choice "
                "for the experimenter. It may sound strange, but while not all institutions are agents, it "
                "would not be far from the truth to say that all agents are institutions. In a sense, agents "
                "are layers of rule systems, institutions all the way down."
            ),
            p(
                "Here is what it suggests: agent economics is institutional economics, or rather, it is useful "
                "to think of it in this manner. We expect this reorientation to aid those who seek to "
                "understand agent behavior. It may also aid those who want to shape that behavior, through "
                "both the agents’ internal rules and the external rules of their interaction."
            ),
            p(
                "Our next project is to explore markets with agents that have memory and can plan ahead. We "
                "will also explore markets where agents can copy themselves. Can they leverage that capacity, "
                "one of their most important, to improve their economic power? As we said, our findings are "
                "limited. But we hope to lay the foundation, both methodological and empirical, for the "
                "systematic study of agentic markets."
            ),
        ),
    )

    sec_data = SectionNode(
        section_id="DataAndCodeAvailability",
        heading="Data and code availability",
        blocks=(
            ParagraphBlock(
                numbered=False,
                inlines=(
                    TextSpan(
                        "The repository, run records and event-journal archives behind this paper are private. "
                        "There is currently no public data archive. The dated reporting packages contain "
                        "reproduction scripts, aggregate summaries, seeds, software-session records and source "
                        "and output hashes. On publication, we will release the specification, the frozen plans "
                        "and the analysis output. The run journals contain the models’ replies, so we will "
                        "release them only as far as the providers’ terms allow."
                    ),
                ),
            ),
        ),
    )

    sec_bib = SectionNode(
        section_id="Bibliography",
        heading="References",
        blocks=(
            ImportedAssetBlock(
                asset_type="bibliography",
                asset_id="bibliography",
                html_src="bibliography/references.html",
                latex_src="bibliography/references.tex",
            ),
        ),
    )

    sec_app = SectionNode(
        section_id="AppendixTables",
        heading="Appendix tables",
        blocks=(
            table_ref(8),
            table_ref(9),
        ),
    )

    footnotes = (
        FootnoteDef(
            number="1",
            inlines=(
                TextSpan(
                    "We describe Mesa-LLM 0.3.2, its latest release when we wrote. Its development version "
                    "makes tools and actions opt-in, with none granted by default. A tool granted to an agent "
                    "can still be handed "
                ),
                CodeSpan("agent"),
                TextSpan(", and through "),
                CodeSpan("agent.model"),
                TextSpan(", all objects in the simulation."),
            ),
        ),
        FootnoteDef(
            number="2",
            inlines=(
                TextSpan(
                    "Our experiments used early versions of baseAgent (Appendix A.11). The framework also has "
                    "an Endo.js core and WebAssembly builds, and version 1.2.0 adds an experimental script "
                    "mode, in which an LLM agent is given the decision rule its coded counterpart runs."
                ),
            ),
        ),
        FootnoteDef(
            number="3",
            inlines=(
                TextSpan(
                    "The change was large enough to meet our registered flag only for GPT-4o-mini, Gemma, and "
                    "Gemini. The check used only markets with the no-loss rule, so it does not tell us what "
                    "the order of prices does without the rule."
                ),
            ),
        ),
        FootnoteDef(
            number="4",
            inlines=(
                TextSpan(
                    "See Appendices B and D for some smaller qualifications. They concern checks at "
                    "temperature zero, Jev’s departure from its planned decoding check, and some ambiguous "
                    "replies."
                ),
            ),
        ),
    )

    return Document(
        metadata=metadata,
        abstract_blocks=abstract_blocks,
        sections=(sec1, sec2, sec3, sec4, sec5, sec6, sec_data, sec_bib, sec_app),
        footnotes=footnotes,
    )


def main() -> int:
    dist_dir = PROJECT_ROOT / "dist"
    html_path = dist_dir / "StatelessAITraders.html"
    tex_path = dist_dir / "StatelessAITraders.tex"
    pdf_path = dist_dir / "StatelessAITraders.pdf"
    roundtrip_html_path = dist_dir / "StatelessAITraders.roundtrip.html"

    print("[1/5] Compiling external table, bibliography, figure, and web assets...")
    compiler = AssetCompiler(PROJECT_ROOT)
    bundle = compiler.compile_all()
    print(f"      Compiled {len(bundle)} imported asset targets.")

    print("[2/5] Writing canonical commodityMoney-standard interactive HTML manuscript...")
    doc = build_document()
    html_text = ir_to_html(doc)
    validate_html_no_hardcoded_assets(html_text)
    html_path.write_text(html_text, encoding="utf-8")

    print("[3/5] Running HTML -> LaTeX -> PDF (xelatex)...")
    build_pdf_from_html(html_path, pdf_path, via="latex", tex_out=tex_path, latex_engine="xelatex")
    validate_latex_no_hardcoded_assets(tex_path.read_text(encoding="utf-8"))

    print("[4/5] Running reverse conversion LaTeX -> HTML...")
    doc_from_latex = latex_to_ir(tex_path.read_text(encoding="utf-8"))
    roundtrip_html = ir_to_html(doc_from_latex)
    validate_html_no_hardcoded_assets(roundtrip_html)
    roundtrip_html_path.write_text(roundtrip_html, encoding="utf-8")

    print("[5/5] Verifying exact bidirectional AST isomorphism...")
    doc_from_html = html_to_ir(html_text)
    if doc_from_html != doc:
        raise AssertionError("HTML -> IR deviated from canonical Document IR.")
    if doc_from_latex != doc:
        raise AssertionError("LaTeX -> IR deviated from canonical Document IR.")
    if roundtrip_html != html_text:
        raise AssertionError("Round-trip HTML string differs from canonical HTML string!")

    print("SUCCESS: All deliverables generated and bidirectional isomorphism verified:")
    print(f"  HTML: {html_path}")
    print(f"  TeX:  {tex_path}")
    print(f"  PDF:  {pdf_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
