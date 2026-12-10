# Manuscript citation-marker resolution — 7 November 2026

**Scope:** four markers in `paper/manuscript.Rmd`: asymmetric-market motivation, ZIP provenance, GD implementation attribution and Smith's alpha. This is a local source-verification record; independent agent and author reviews remain pending. No source or simulation identity files were changed.

## Cliff and Bruten, HPL-97-91

- Original report scan: [HPL-97-91](https://shiftleft.com/mirrors/www.hpl.hp.com/techreports/97/HPL-97-91.pdf); [preserved HP report page](https://shiftleft.com/mirrors/www.hpl.hp.com/techreports/97/HPL-97-91.html).
- Visually inspected cover: Dave Cliff and Janet Bruten; *Minimal-Intelligence Agents for Bargaining Behaviors in Market-Based Environments*; HP Laboratories Bristol; HPL-97-91; August 1997. The scan contains 134 PDF pages, including preliminaries. SHA-256: `ae71e14316e9854feb54e5cc1d3aafa1f6d9381e3aa3d35821f949699905dc08`.
- The cover abstract supports the asymmetric-schedule motivation and identifies ZIP. Contents place the critique in Section 5. ZIP heuristics and adaptation are in Sections 6.1–6.2; Appendix A.4.2, printed pp. 80–83, supplies the update code. Printed pp. 80–82 were visually checked; OCR served navigation only.
- Implementation comparison: `sim/ac_sim.py`, `Run.zip_alter`, `Run.zip_event` and `zip_learning`; `config/experiment1_v16.json`, `informed_controls.zip_published`. Learning-rate/momentum and target-price operations have source precedents. The experiment's grid/feed conventions and latent/posted learning variants remain explicit adaptations, with no claim of exact replication.
- Metadata conflict resolved: [Bristol's institutional record](https://research-information.bris.ac.uk/en/publications/minimal-intelligence-agents-for-bargaining-behaviors-in-market-ba/) lists a single-author June record. The canonical entry identifies the specific two-author August HP version actually inspected. The live HP PDF endpoint was inaccessible; the accessible file preserves the original report pages, rather than supplying a secondary description.

## Gjerstad and Dickhaut, 1998

- [Publisher record](https://www.sciencedirect.com/science/article/pii/S0899825697905765), DOI `10.1006/game.1997.0576`; [original article PDF hosted at Iowa State](https://faculty.sites.iastate.edu/tesfatsi/archive/tesfatsi/PriceFormationDA.Gjerstad.pdf).
- Title page verifies authors, venue, year and pp. 1–29. Sections 2.4.1–2.4.2 describe expected-surplus choice, acceptance beliefs and trade-history memory. Section 2.4.4 extends beliefs using cubic splines; Section 3.3 reports memory length five. The DOI endpoint was not accessible through the web tool, but the publisher record and original body were accessible.
- `Run.gd_window`, `Run.gd_belief` and `Run.policy_gd` document the experiment's history window and legal-grid evaluation. The manuscript attributes the approach to the article and identifies the missing spline step as an implementation difference. It no longer presents the entire implemented rule as a verified literal reproduction.

## Smith, 1962

- [Publisher record](https://www.journals.uchicago.edu/doi/10.1086/258609), DOI `10.1086/258609`; [JSTOR issue](https://www.jstor.org/stable/i332100); [original article scan](https://lorko.sk/wp-content/uploads/2023/08/Smith1962.pdf).
- Records and scan title page agree: Vernon L. Smith, *An Experimental Study of Competitive Market Behavior*, *Journal of Political Economy* 70(2), April 1962, pp. 111–137. This is the original article, not the similarly titled June item at p. 322.
- Printed p. 116 defines alpha using transaction-price dispersion about equilibrium, scaled by that price in percent. The manuscript states the experiment's competitive-interval midpoint convention. `Run.end_period`'s `rmsd` and `alpha` calculations in `sim/ac_sim.py` agree with that description and leave the metric undefined for a no-trade period.

## Canonical reference and claim checks

- Added `CliffBruten1997HPL9791` and `Smith1962Competitive` to the project's canonical bibliography and static manuscript reference list; retained `GjerstadDickhaut1998` and refined its verification note.
- Replaced all four manuscript markers and removed the obsolete reference-list note that described them as unresolved. Other source records retain their existing scope; no blanket full-text verification is claimed for Smith 1982 or unrelated literature.
- The manuscript's R chunks, results and registered classifications are preserved. Frozen configurations retain their original historical annotation strings and hashes.
- The literature-library build/check synchronizes navigation records. Its `UNVERIFIED` ceiling remains: generated library structure and bibliographic/source checks do not constitute human acceptance of all claims.
