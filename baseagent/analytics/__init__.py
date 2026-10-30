"""baseagent.analytics — the data side of analytics as a framework feature (report 06,
`Projects/VisualizationAndTrace/06-analytics-applications-for-baseagent.md` §6.1). EXPERIMENTAL in 1.1: outside
SemVer until the formats settle (`STABILITY.md`).

    declare   Declaration, Reporter, freeze      F6: what a model declares; read-only scalar facets (POLA)
    collect   Collector, Table                   F1: sampling with a recorded schedule point; tidy tables (JSON, CSV)
    record    run_one, code_identity, ...        F2: the run record `baseagent-run/v1`, failed runs included
    batch     run_batch, python -m ...batch      F3: replications, factorial, Latin hypercube, rows files
    outdir    OutputDir                          F3's scoped grant: create-only writes under one directory

Plain models only in v1. Nothing here edits `baseagent/model.py` or `baseagent/agent.py` (Experiment 1's harness
identity); collection drives a model from outside, through `model.step()`. The applications that read these files
live in `analytics/` at the repository root.
"""
from .collect import Collector, Table
from .declare import Declaration, DeclarationError, Reporter, freeze
from .outdir import OutputDir, OutputDirError
from .record import code_identity, config_id, host_identity, run_one

__all__ = ["Collector", "Table", "Declaration", "DeclarationError", "Reporter", "freeze", "OutputDir",
           "OutputDirError", "code_identity", "config_id", "host_identity", "run_one"]
