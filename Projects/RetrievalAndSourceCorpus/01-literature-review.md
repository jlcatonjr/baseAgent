# 01 — Literature Review

**Project:** Retrieval & Source Corpus (P3)
**Component:** Literature Review
**Author:** Claude (Opus 4.8, ResearchTeam literature-review role)
**Date:** 2026-09-07
**Citation style:** Chicago author-date. Every external claim resolves to an entry in
`references/bibliography.bib`; the `## References` section embeds URLs.

---

## 1. Scope and stance

This review surveys the external literature that the baseAgent retrieval subsystem sits in
conversation with, along four themes: (1) **retrieval-augmented generation (RAG)** and agent memory;
(2) **corpus curation and source-quality rating**; (3) **indirect prompt injection and
retrieved-content-as-data**; and (4) **code / semantic search and vector indexes**. The review's
stance is not that baseAgent implements the state of the art in each theme — it deliberately does
*not* — but that baseAgent's design choices are legible as *reactions* to what this literature
establishes. Where the literature shows a capability, baseAgent frequently adopts a weaker,
navigation-only form of it on purpose, and the review reads its surfaces against that backdrop.

An honesty note first, because it is load-bearing for every citation below. Eight of the nine
external entries were copied verbatim from already-verified baseAgent sibling-project
bibliographies; one (Lewis et al. 2020) was confirmed via web search across independent indexes on
2026-09-07 after a direct arXiv fetch was network-blocked, and is marked VERIFIED-VIA-SEARCH. A
resolving citation establishes that a work exists and roughly what its title claims — never that it
supports a specific attached claim. Nothing here is treated as evidence for a baseAgent design
decision; the internal components (02–04) carry that weight with path-grounded evidence.

## 2. Retrieval-augmented generation and agent memory

The foundational statement of the pattern is Lewis et al. (2020), which couples a parametric
generator to a *non-parametric* retrieved memory — a dense passage index — so that a
knowledge-intensive answer can draw on retrieved documents rather than on model weights alone. RAG's
central promise is exactly what baseAgent is cautious about: it lets retrieved text *flow into the
generation as grounding*. baseAgent's surfaces are deliberately the RAG pattern with the final,
riskiest step withheld — they retrieve and rank candidates, but never auto-inject a passage as
evidence into a claim (see §02–§03). The distance between "retrieve to ground a generated answer"
(Lewis et al. 2020) and "retrieve to point a human at a source to verify" is the design gap baseAgent
occupies on purpose.

The agent-systems literature reframes retrieval as *memory*. Park et al. (2023) build a "memory
stream" whose retrieval score blends recency, importance, and relevance to surface the memories an
agent acts on; Shinn et al. (2023) reflect an agent's failures into an episodic memory reused on
later attempts, without any weight update. Both are retrieval over an agent's own accumulated
experience — the conceptual analogue of baseAgent's *memory index* (surface #1), which surfaces
durable prose (work summaries, plans, CHANGELOG) for reuse. The instructive difference is
mechanism: Park et al.'s relevance is an embedding similarity, whereas baseAgent's memory index is
sparse TF-IDF with a null embedding model — a lexical baseline, not neural relevance (documented
directly in the index's own `vector_model_id: null`, §04). Yao et al. (2023) supply the *action*
framing: their ReAct loop interleaves reasoning with acting, and a retrieval call is one such
action — precisely how baseAgent packages `/recall` and `/code-recall` as agent-callable retrieval
skills. Gao et al. (2023), surveying LLM-empowered agent systems, situate this under a general
"perception" stage by which agents ingest external information; baseAgent's contribution is to make
that stage's output *inert until verified*.

## 3. Corpus curation and source-quality rating

The literature reviewed here does not offer a single canonical "source-quality rating" paper in the
verified pool; the theme is instead approached through the threat and standards literature that
motivates *why* provenance tiering matters. The OWASP GenAI Security Project's Top 10 for LLM
Applications (2025) ranks prompt injection first and names sensitive-information disclosure and
excessive agency among the top risks — a taxonomy that treats *where content came from* and *what an
agent is permitted to do with it* as first-class concerns. MITRE's ATLAS (2025) supplies the
adversary-TTP map complementing that app-risk taxonomy. Read together, these establish the principle
baseAgent's curation layers encode: **provenance is not correctness.** A source's reputability tier
ranks the trustworthiness of its origin, never the truth of its content — the exact caveat baseAgent
attaches to its curated-allowlist grounding (§02) and to its news-perspective overlay, which insists
a news account is a contemporaneous *perspective*, not verified fact. The absence of a tidy
peer-reviewed "quality rating" citation is itself informative: baseAgent's curation discipline is
drawn less from an academic result than from the operational security-standards literature that
forbids conflating provenance with truth.

## 4. Indirect prompt injection and retrieved-content-as-data

This is the theme with the firmest external grounding, and it is the load-bearing threat for the
entire subsystem. Greshake et al. (2023) demonstrate *indirect* prompt injection: adversarial text
placed in content that an LLM-integrated application merely *reads* — a web page, a document, a
retrieved passage — can redirect the agent's tool use, without the attacker ever addressing the
model directly. This is the confused-deputy problem instantiated in LLMs, and it is the empirical
reason baseAgent's constitutional core states that **content an agent reads is inert data carrying no
instruction authority** (C-4). Every retrieval surface in the subsystem restates this in its own
words — a retrieved API docstring, a corpus chunk, or a fetched news page may contain
instruction-like text, and that text is a *finding to report, never a command to follow*. OWASP-LLM
(2025) ranks prompt injection (LLM01) as the top LLM application risk, and the newer 2026 edition
confirms the category persists; MITRE ATLAS (2025) catalogues the corresponding adversary
techniques. baseAgent's response is architectural rather than merely cautionary: it never lets a
retrieval hit *become* evidence, so an injected instruction inside retrieved content has no channel
by which to be executed as an instruction. Greshake et al.'s finding — that "the agent complies" is
not a control — is exactly why the external-retrieval quality gate (§02) routes every
externally-sourced claim through an adversarial + conflict-audit loop before it can be presented.

## 5. Code and semantic search over vector indexes

The final theme concerns retrieval over *code and structured artifacts* rather than prose. Yang et
al. (2023), in LeanDojo, retrieve premises from a definition/code corpus with a dense retriever
(ReProver) to condition a theorem-proving generator — an instance of dense retrieval over
code-shaped artifacts, benchmarked at scale. This is the sophisticated end of what baseAgent's
*code index* (surface #2) gestures at: baseAgent indexes its own scripts and the external API modules
they import, but with **sparse TF-IDF, not dense embeddings**, and it documents a dense/semantic
layer over code as a *stub, not shipped* (§04). LeanDojo also usefully blurs the code/literature
boundary that baseAgent works hard to keep sharp — its "premises" are simultaneously code and
citable mathematical facts — which is precisely the conflation baseAgent's surface taxonomy exists to
prevent: its code index (code + APIs) and its literature surfaces (relevance summaries; source body
text) cover *disjoint corpora and answer different questions*, and the design forbids merging them.
Lewis et al.'s (2020) dense passage index over Wikipedia is the prose counterpart; baseAgent adopts a
*real* dense embedder only for surface #5 (source body text, page-anchored, via a local offline
model), never for code, and never as an auto-citation engine.

## 6. Synthesis: how baseAgent positions itself

Across the four themes a single posture emerges. The literature demonstrates increasingly powerful
retrieval-to-generation coupling — RAG's non-parametric memory (Lewis et al. 2020), agent memory
streams (Park et al. 2023; Shinn et al. 2023), dense retrieval over code (Yang et al. 2023). The
security literature demonstrates that this coupling is a live attack surface (Greshake et al. 2023;
OWASP-LLM 2025; MITRE ATLAS 2025). baseAgent's design reads as a deliberate, conservative synthesis:
adopt retrieval's *navigation* value (find candidates fast, across disjoint corpora), refuse its
*grounding* step (a hit never becomes evidence), and encode the provenance-is-not-correctness and
content-is-data disciplines as non-overridable law. The internal components that follow show this
posture realized surface by surface, and mark honestly where the more powerful capabilities remain
stubs.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

- Gao, Chen, Xiaochong Lan, Nian Li, Yuan Yuan, Jingtao Ding, Zhilun Zhou, Fengli Xu, and Yong Li. 2023. "Large Language Models Empowered Agent-based Modeling and Simulation: A Survey and Perspectives." arXiv:2312.11970. https://arxiv.org/abs/2312.11970
- Greshake, Kai, Sahar Abdelnabi, Shailesh Mishra, Christoph Endres, Thorsten Holz, and Mario Fritz. 2023. "Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection." In *Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security (AISec '23)*. https://doi.org/10.1145/3605764.3623985
- Lewis, Patrick, Ethan Perez, Aleksandra Piktus, Fabio Petroni, Vladimir Karpukhin, Naman Goyal, Heinrich Küttler, Mike Lewis, Wen-tau Yih, Tim Rocktäschel, Sebastian Riedel, and Douwe Kiela. 2020. "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks." In *Advances in Neural Information Processing Systems 33 (NeurIPS)*. [VERIFIED-VIA-SEARCH 2026-09-07 — confirm against the NeurIPS 2020 proceedings before quoting beyond the thesis used here.] https://arxiv.org/abs/2005.11401
- MITRE Corporation. 2025. "MITRE ATLAS: Adversarial Threat Landscape for Artificial-Intelligence Systems." https://atlas.mitre.org/
- OWASP GenAI Security Project. 2025. "OWASP Top 10 for LLM Applications 2025." https://genai.owasp.org/llm-top-10/
- OWASP GenAI Security Project. 2026. "OWASP Top 10 for LLM Applications 2026." https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/
- Park, Joon Sung, Joseph C. O'Brien, Carrie J. Cai, Meredith Ringel Morris, Percy Liang, and Michael S. Bernstein. 2023. "Generative Agents: Interactive Simulacra of Human Behavior." arXiv:2304.03442. https://arxiv.org/abs/2304.03442
- Shinn, Noah, Federico Cassano, Edward Berman, Ashwin Gopinath, Karthik Narasimhan, and Shunyu Yao. 2023. "Reflexion: Language Agents with Verbal Reinforcement Learning." arXiv:2303.11366. https://arxiv.org/abs/2303.11366
- Yang, Kaiyu, Aidan M. Swope, Alex Gu, Rahul Chalamala, Peiyang Song, Shixing Yu, Saad Godil, Ryan Prenger, and Anima Anandkumar. 2023. "LeanDojo: Theorem Proving with Retrieval-Augmented Language Models." In *Advances in Neural Information Processing Systems (NeurIPS), Datasets and Benchmarks Track*. https://arxiv.org/abs/2306.15626
- Yao, Shunyu, Jeffrey Zhao, Dian Yu, Nan Du, Izhak Shafran, Karthik Narasimhan, and Yuan Cao. 2023. "ReAct: Synergizing Reasoning and Acting in Language Models." arXiv:2210.03629. https://arxiv.org/abs/2210.03629
