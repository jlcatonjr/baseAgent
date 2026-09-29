# ZTreeTranslation: working with z-Tree and translating z-Tree treatments into baseAgent

> **Target reader:** baseAgent contributors and the agent team. It explains what this project contains
> and in what order to read it.

z-Tree (Fischbacher 2007) is a widely used platform for computerized laboratory economic
experiments. In it, human subjects act through z-Leaf screens, and a server runs programs over a
relational in-memory database. This project gives baseAgent the expertise to work with z-Tree
treatments and to translate them into baseAgent models in C, C++, Rust, Python, Julia, JS, and
Endo.js/SES. Human subjects become POLA-endowed agents, whose policies can be scripted, rule-based, or
LLM-augmented. The primary authority is the z-Tree 4.1 manual
(Fischbacher, Bendrick, and Schmid 2019), which was read in full. Semantic claims are pinned to it
as `[ZT §x.y]`.

## Contents and reading order

| Doc | Purpose |
|---|---|
| `01-ztree-platform-reference.md` | z-Tree as a translator needs it: architecture, files, the stage tree, the database, the language, **the evaluation model**, scope, stage flow, markets, matching, time, authority-bearing features, operations, and the `[UNSPECIFIED]` register |
| `02-translation-guide.md` | the two translation modes (R/I), the concept map, subjects-as-agents, the **preservation contract**, randomness, **POLA mapping**, per-language idioms (7 targets), the validation ladder, the procedure and translation record |
| `03-worked-translations.md` | the public-goods game for 7 targets in 6 source files (JS and Endo share one). Five targets were built and ran with identical Replay output and checksum bit pattern; Julia is not built, and Endo ran only unhardened. Also the contracts-table double auction, with observed results and recorded departures. |
| `04-development-report.md` | how this project was built, audited, and revised, with its status and limits |
| `05-mac-handoff-plan.md` | the audited plan for finishing the open items from the operator's Mac (phases P0–P6, gates, checklist) |
| `examples/` | `zt_semantics.py` (Mode-R kernel with manual-documented tests), `public_goods/` (`SPEC.md` + `pg.{py,c,cpp,rs,mjs,jl}`), `double_auction/da.py`, `run_all.sh` |
| `agent-docs/ztree-expert-agent.md` | the authoritative contract of the `@ztree-expert` agent |
| `references/bibliography.bib` | verified references (3 keys) |

Quick check: `bash Projects/ZTreeTranslation/examples/run_all.sh`. Exit code 0 means the kernel
tests pass and every built port agrees.

## References

Fischbacher, Urs. 2007. "z-Tree: Zurich Toolbox for Ready-made Economic Experiments." *Experimental Economics* 10 (2): 171–178. https://doi.org/10.1007/s10683-006-9159-4.

Fischbacher, Urs, Katharine Bendrick, and Stefan Schmid. 2019. *z-Tree 4.1 Tutorial and Reference Manual*. University of Zurich, Department of Economics; Thurgau Institute of Economics at the University of Konstanz. https://www.ztree.uzh.ch/static/doc/manual_v4.pdf.
