"""A12 item 6: the registry's `prompt_regime` column (blank for pre-existing rows) and Experiment 1's rows."""
import csv

from experiments.harness.spec import REGISTRY_PATH, get_spec, load_registry


def test_prompt_regime_column_exists_and_is_blank_for_existing_rows():
    with open(REGISTRY_PATH, newline="") as f:
        rows = list(csv.reader(f))
    header = rows[0]
    assert header[-1] == "prompt_regime"
    assert all(len(r) == len(header) for r in rows if r), "every row is padded to the header width"
    specs = load_registry()
    assert all(s.prompt_regime == "" for s in specs if not s.id.startswith(("ZI-E1", "CDA-E1H")))


def test_experiment1_tier_rows():
    a, b = get_spec("ZI-E1A"), get_spec("ZI-E1B")
    assert a.prompt_regime == "induced value, Tier A" and b.prompt_regime == "induced value, Tier B"
    for s in (a, b):
        # Experiment 1 runs in Kevin Vallier's simulation, not the G2 runner: not a `built` runner seam.
        assert (s.abm, s.provenance, s.phenomenon, s.status) == ("ZI", "P2", "PE-EFF", "build")
