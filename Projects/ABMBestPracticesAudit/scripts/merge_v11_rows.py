"""Merge the catalogue-v1.1 rows (E-OUT-09..11) into data/findings-<target>.json.
Rows were assessed by @abm-methodology-expert (read-only, 2026-10-12) and returned as a change-proposal; the lead
auditor wrote and ran the three E-OUT-11 probes it specified and re-scored those rows from their output.
Run: python3 scripts/merge_v11_rows.py (idempotent: replaces rows with the same error_id)."""
import json, pathlib
D = pathlib.Path(__file__).resolve().parents[1] / "data"
BY = " [Assessed by @abm-methodology-expert, catalogue v1.1, 2026-10-12.]"
def row(eid, v, sev, ev, probe, obs, rec=""):
    return dict(error_id=eid, verdict=v, severity=sev, evidence=ev, probe=probe, observation=obs + BY, recommendation=rec)
def P(path, lines=None, note=None):
    d = {"path": path}
    if lines: d["lines"] = lines
    if note: d["note"] = note
    return d
AX = "Projects/SpecificABMModelResearchProjects/AxtellFirmModel/"
BV = AX + "agent-docs/schuler-source/docs/BASELINE_VALIDATION.md"
EX = "Projects/AgenticCapital/experiment1/"
ROWS = {
 "architecture": [
  row("E-OUT-09","n/a","none",[],None,"Applies to models and experiments only; the framework estimates no scaling law or distribution."),
  row("E-OUT-10","n/a","none",[P("augment/validity.py","66-76","MOVED takes a caller-supplied seed-to-seed noise floor")],None,
      "Applies to models and experiments only; the framework reports no intervals. The MOVED gate leaves the unit of replication to the caller and does not check it."),
  row("E-OUT-11","n/a","none",[P("augment/validity.py","80-92","two_control compares three scalars")],None,
      "Applies to models and experiments only. Note for callers: the WHY gate takes one number per arm, so it cannot see a multimodal treatment distribution; letting it accept samples would help."),
 ],
 "model-schelling": [
  row("E-OUT-09","n/a","none",[P("tests/test_schelling.py","95-103","outputs are the segregation index and unhappy count")],None,"No scaling or distribution-law claim."),
  row("E-OUT-10","n/a","none",[P("tests/test_schelling.py","22-30,95-103","point values from one seed")],None,"No interval or test is reported; single-seed reporting is scored under E-OUT-03/04."),
  row("E-OUT-11","pass","none",[P("Projects/ABMBestPracticesAudit/data/probes/schelling_series_threshold.json",None,"20 seeds per threshold; final segregation sd 0.0074 at 0.55")],
      "probes/schelling_series_threshold.py",
      "Across 20 seeds the final segregation index is tightly concentrated at every threshold from 0.3 to 0.55, and every run ends with no unhappy agents at 200 ticks; no run ends in a different state. Scope: 30x30, density 0.8, radius 1."),
 ],
 "model-sugarscape": [
  row("E-OUT-09","n/a","none",[P("Projects/DistributedGeneticAlgorithms/03-implementation-and-experiments.md","93-101,150-153","fitness against log generations is descriptive; the scaling law is explicitly not tested")],None,
      "No scaling exponent or distribution law is estimated."),
  row("E-OUT-10","pass","none",[P("experiments/dga_experiments.py","60-65","one value per seed"),P("experiments/dga_experiments.py","208-211,220","noise floor from cross-seed run pairs")],None,
      "Every summary, sign count and noise floor is formed across seeds (the run is the unit). Scope: the --full profile."),
  row("E-OUT-11","partial","medium",[P("Projects/ABMBestPracticesAudit/data/probes/sugarscape_multimodality.json",None,"7 arms x 20 seeds x 120 ticks, n=300: no extinctions, no arm flagged"),
      P("experiments/results/SUMMARY.md","18","E3 reports means over seeds"),P("experiments/dga_experiments.py","125-128,190-194","E3 means; E6 summary")],
      "probes/sugarscape_multimodality.py",
      "No run goes extinct and no outcome splits into separate modes, so the feared mixture of extinct and surviving runs does not occur. But the E3 mixed-breed arm is strongly path-dependent: across 20 seeds its final basic-breed share runs continuously from 0.06 to 0.95 and mean welfare from 2.7 to 22.7, so the harness's 6-seed mean of either describes no typical run. The single-breed and E6 arms are tight (basic share 0.85-0.98 and 0.63-0.83).",
      "Report E3 mixed-arm outcomes as distributions (per-seed values or deciles) over more seeds, and treat breed share there as path-dependent rather than as a converged quantity."),
 ],
 "model-axtell-firms": [
  row("E-OUT-09","fail","high",[
      P(BV,"53,56,87-96","rank-size and size-dispersion slopes by OLS on log-log data, with OLS SE"),
      P(BV,"133-135,145-146","'20/20 negative': dispersion 'consistently decreases'"),
      P(AX+"agent-docs/results/axtell-emergent-findings.md","30-36","'consistent with power-law / Zipfian' from count ratios, no estimator"),
      P(AX+"01-literature-review.md","75-82","repeats it")],
      "probes/axtell_scaling_robust.py",
      "Two scaling claims rest on estimators unsuited to them. (1) The vendored validation's 'consistently decreases' comes from OLS of log sample-sd on log size over groups as small as 3, which is biased low where groups are sparse; weighted or log-binned fits give 7/20 or 12/20 seeds negative with medians between -0.009 and +0.017, so its sign is not established. (2) The rank-size exponent is an OLS fit to log rank on log size with an SE that treats points as independent, the method Clauset et al. warn against; and baseAgent's docs call the sizes Zipfian from a 'constant ratio' whose cited values (0.38, 0.47, 0.63, 0.68) are not constant, while a constant ratio would indicate a geometric tail.",
      "Fit the size tail by maximum likelihood with x_min chosen by KS distance, test goodness of fit by bootstrap, and compare with lognormal and exponential (Clauset et al. 2009). For growth dispersion use weighted or binned fits with seed-level intervals. Remove the 'constant ratio' wording. Whether the article may say 'power law' is the authors' call."),
  row("E-OUT-10","partial","medium",[P(BV,"84-96","OLS SEs on 67,844 pooled firm-size and 31,559 pooled growth observations"),
      P(BV,"107-111,118-122","upstream labels those SEs non-inferential, then uses per-seed metrics"),
      P(AX+"agent-docs/results/axtell-emergent-findings.md","48-64","negative result from one table pooled over firm-periods and 8 seeds")],
      "probes/axtell_stopping.py",
      "Upstream prints OLS standard errors that treat serially dependent firm-period observations as independent, though it labels them descriptive and then uses the seed as the unit. baseAgent's own section 4 draws its conclusion from one table pooled across firm-periods and 8 seeds, with no seed-level interval; pooled counts in the tens of thousands suggest a precision 8 seeds do not have.",
      "Drop the pooled OLS SEs from anything carried into the article, or use seed-clustered or block-bootstrap intervals; restate section 4 with per-seed statistics."),
  row("E-OUT-11","partial","low",[P("Projects/ABMBestPracticesAudit/data/probes/axtell_multimodality.json",None,"20 seeds x 50 periods: largest firm 21..46 for 18 seeds, then 69 and 72"),
      P(AX+"agent-docs/results/axtell-emergent-findings.md","15-20","8-seed means, no per-seed values")],
      "probes/axtell_multimodality.py",
      "Over 20 seeds, n firms, mean effort, free-rider share and singleton share are unimodal and tight (sd 15.9 firms; 0.008; 0.015; 0.02). The largest firm is right-skewed: 18 seeds between 21 and 46, two at 69 and 72, so its mean (36.0) sits above the median (33.5) and an 8-seed mean of it is unstable. A heavy tail in a maximum statistic, not two states.",
      "Report the largest firm's median and range beside or instead of its mean, and per-seed values for every outcome."),
 ],
 "model-zi-traders": [
  row("E-OUT-09","n/a","none",[P("models/zi_traders.py","460-473","outputs are efficiency, prices and trades")],None,"No scaling or distribution-law claim."),
  row("E-OUT-10","n/a","none",[P("models/zi_traders.py","476-490","main() prints seed-0 point estimates")],None,"No interval or test is reported. If intervals are added, the seed should stay the unit (periods share one stream)."),
  row("E-OUT-11","pass","none",[P("Projects/ABMBestPracticesAudit/data/probes/zi_period_termination.json",None,"20 seeds: efficiency 0.9424-0.9684 at the default cap")],
      "probes/zi_period_termination.py","Run efficiency over 20 seeds spans 0.026 with no separate regime. Price metrics' across-seed distributions were not probed."),
 ],
 "model-cda": [
  row("E-OUT-09","n/a","none",[P("models/cda/model.py","357-360","output is mean period efficiency")],None,"No scaling or distribution-law claim."),
  row("E-OUT-10","pass","none",[P("experiments/harness/cda_parity_check.py","208-226","each run reduced to one efficiency; half-width = sd across runs / sqrt(n runs)")],None,
      "The only interval in the target uses the run as its unit."),
  row("E-OUT-11","pass","none",[P("Projects/ABMBestPracticesAudit/data/probes/cda_multimodality.json",None,"9 cells x 200 seeds x 5 periods: no cell flagged")],
      "probes/cda_multimodality.py",
      "No cell's run-efficiency distribution is multimodal over 200 seeds (Kevin's symmetric world, 5 periods). In kevin_cda with ZI-U every unit trades every period, so efficiency is the constant 0.0735 by construction (total gains do not depend on prices when all units trade); that cell's efficiency measures nothing about price formation. The call market with ZI-U is right-skewed near zero (mean 0.044, sd 0.089).",
      ""),
 ],
 "experiment1": [
  row("E-OUT-09","n/a","none",[P(EX+"spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md","1114-1123","estimands: efficiency, price error, loss shares")],None,"No scaling or distribution-law claim."),
  row("E-OUT-10","pass","none",[P(EX+"spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md","1105-1106,1114,1162-1163","run-level estimands; run-level bootstrap"),
      P(EX+"analysis/analyze.py","596-602,620-633","one record per run"),P(EX+"config/analysis_v6.json","20","resampled at the run level")],None,
      "Every confirmatory interval treats the run as the unit. No pilot result file was opened."),
  row("E-OUT-11","partial","low",[P(EX+"analysis/analyze.py","612-617","price contrast unassessable if <80% of runs trade"),
      P(EX+"analysis/analyze.py","635-658","collapse sensitivity for efficiency"),P(EX+"analysis/analyze.py","677-685","per-cell minimum and lower-tail count, efficiency only")],None,
      "The likeliest bimodality (functioning runs against collapsed ones) is handled: efficiency's lower tail is reported beside every claim, and price contrasts are gated on trading. No shape summary is reported for price error or loss shares, so a split between two functioning regimes in an LLM cell would not show. Not checked on data, under the exposure rule.",
      "Add per-cell deciles or a histogram for every run-level estimand: for control cells now, and for LLM cells in the final report."),
 ],
}
for t, rows in ROWS.items():
    p = D / f"findings-{t}.json"; d = json.loads(p.read_text())
    ids = {r["error_id"] for r in rows}
    d["results"] = [r for r in d["results"] if r["error_id"] not in ids] + rows
    d["catalogue_version"] = "1.1"
    p.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
print("merged")
