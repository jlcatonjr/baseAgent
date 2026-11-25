"""X9 (the Experiment 2 card screen) mutants: id, file, [(original text, mutated text), ...], tests.

Run: python x9-mutants.py <repository root>. Each mutant is applied in place to the named file (every original text
must occur exactly once), its tests run, and the file is restored; prints one line per mutant and the count killed.
`BASE-noop` changes only a comment and must survive.
"""
import os
import pathlib
import subprocess
import sys

CS = "experiments/exp2/card_screen.py"
T = "tests/test_exp2_card_screen.py"
FROZEN = ('    if p.get("pins_frozen") is not True:\n        raise Refused("REFUSED: --live needs the frozen cards',
          '    if False:\n        raise Refused("REFUSED: --live needs the frozen cards')
M = [
    ("BASE-noop", CS, [("Refused = PP.Refused", "Refused = PP.Refused  # noop")], T),
    # @security condition 2
    ("S01-require-frozen-removed", CS, [FROZEN], T),
    ("S02-approval-after-key", CS, [
        ("live=a.live, check_approval=check_approval,", "live=a.live, check_approval=lambda p: None,"),
        ('    budget = PP.Budget(approval["spend_cap_usd"], ledger_path())',
         '    check_approval(p)\n    budget = PP.Budget(approval["spend_cap_usd"], ledger_path())')], T),
    ("S03-ceiling-not-in-plan", CS, [("                cap_ceiling_usd=SCREEN_CAP_CEILING_USD, gate_sources",
                                      "                gate_sources")], T),
    ("S04-item-x10", CS, [('ITEM = "X9"', 'ITEM = "X10"')], T),
    # the key check
    ("K01-frozen-pins-not-checked", CS, [("out[label] = require_pin(spec, options(cfg, c), frozen[label]).record()",
                                          "out[label] = pin_for(spec, options(cfg, c)).record()")], T),
    ("K02-missing-pin-allowed", CS, [("            if label not in frozen:\n                raise",
                                      "            if label not in frozen and False:\n                raise")], T),
    ("K03-frozen-flag-ignored", CS, [("        if frozen:\n            if label", "        if False:\n            if label")],
     T),
    ("K04-plan-never-frozen", CS, [("template_pins=pins, pins_frozen=frozen,", "template_pins=pins, pins_frozen=False,")],
     T),
    ("K05-freeze-not-in-check-approval", CS, [("    require_frozen(p)                         # before the approval",
                                               "    pass                                      # before the approval")], T),
    ("K06-freeze-not-in-run-live", CS, [("    cs = cells(cfg)\n    require_frozen(p)\n", "    cs = cells(cfg)\n")], T),
    ("K07-run-live-ignores-pin-drift", CS, [('    if not frozen or pins != p["template_pins"]:', "    if not frozen:")], T),
    ("K08-run-live-ignores-unfrozen", CS, [('    if not frozen or pins != p["template_pins"]:',
                                            '    if pins != p["template_pins"]:')], T),
    # usable: the driver's
    ("U01-breach-check-off", CS, [('    if contract == "reasoning-off":', '    if contract == "never":')], T),
    ("U02-invalid-ignored", CS, [("    if invalid:\n        reached, usable, why", "    if False:\n        reached, usable, why")],
     T),
    ("U03-always-usable", CS, [('reached, usable, why = True, ch.decided_by == "llm", ch.reason',
                                'reached, usable, why = True, True, ch.reason')], T),
    ("U04-breach-before-invalid", CS, [
        ('    if invalid:\n        reached, usable, why = False, None, "invalid-usage"\n    elif breach:\n'
         '        reached, usable, why = False, None, DC.REASONING_BREACH',
         '    if breach:\n        reached, usable, why = False, None, DC.REASONING_BREACH\n    elif invalid:\n'
         '        reached, usable, why = False, None, "invalid-usage"')], T),
    ("U05-breach-counted-unusable", CS, [('        reached, usable, why = False, None, DC.REASONING_BREACH',
                                          '        reached, usable, why = True, False, DC.REASONING_BREACH')], T),
    ("U06-contract-not-wired", CS, [('v = classify(card, text, m, c["contract"], reports)',
                                     'v = classify(card, text, m, "explicit-effort", reports)')], T),
    ("U07-non-string-not-empty", CS, [('    return str(reply) if isinstance(reply, str) else ""', "    return str(reply)")],
     T),
    ("U08-rate-over-all-replies", CS, [("usable_rate=(usable / len(reached)) if reached else None",
                                        "usable_rate=(usable / len(rs)) if rs else None")], T),
    ("U09-breach-ignored-counts-invalid", CS, [('    not_invalid = [r for r in rs if r.get("why") != "invalid-usage"]',
                                                "    not_invalid = list(rs)")], T),
    # intervals and X26
    ("I01-cp-one-sided-as-two", CS, [("    return [round(cp_lower(k, n, 0.025), 6), round(cp_upper(k, n, 0.025), 6)]",
                                      "    return [round(cp_lower(k, n, 0.05), 6), round(cp_upper(k, n, 0.05), 6)]")], T),
    ("I02-x26-upper-two-sided", CS, [("round(cp_upper(len(breached), n, 0.05), 6)",
                                      "round(cp_upper(len(breached), n, 0.025), 6)")], T),
    ("I03-rows-untagged", CS, [("                source=SOURCE, cell=label,", "                cell=label,")], T),
    # the gates
    ("G01-approval-ceiling", CS, [("cap_ceiling=SCREEN_CAP_CEILING_USD, git_", "cap_ceiling=1e9, git_")], T),
    ("G02-never-live", CS, [("live=a.live, check_approval", "live=False, check_approval")], T),
    ("G03-dry-run-cap", CS, [("cap=SCREEN_CAP_CEILING_USD, live=", "cap=1e9, live=")], T),
    ("G04-budget-uncapped", CS, [('PP.Budget(approval["spend_cap_usd"], ledger_path())', "PP.Budget(1e9, ledger_path())")],
     T),
    ("G05-resume-off", CS, [("            if (label, sid) in done:\n                continue",
                             "            if False:\n                continue")], T),
    ("G06-card-check-off", CS, [('if card is None or hashlib.sha256(card.text.encode()).hexdigest() != r["prompt_sha256"]:',
                                 "if card is None:")], T),
    ("H01-module-not-hashed", CS, [('    own = {"card_screen.py": pathlib.Path(__file__).resolve(),\n', "    own = {\n")], T),
    ("H02-driver-not-hashed", CS, [('           "ac_sim_exp2.py": DRIVER,\n', "")], T),
    # the panel and the run cards
    ("P01-disjoint-check-off", CS, [('    if clash:\n        raise Refused(f"ABORT: {len(clash)} panel',
                                     '    if False:\n        raise Refused(f"ABORT: {len(clash)} panel')], T),
    ("P02-vacuity-guard-off", CS, [("    if not run:\n        raise Refused", "    if False:\n        raise Refused")], T),
    ("P03-residue-rule-off", CS, [("if v % 7 != 5 and v not in run_values", "if v not in run_values")], T),
    ("P04-no-edge-states", CS, [("EDGE_BUYERS = (13, 17)", "EDGE_BUYERS = ()")], T),
    ("P05-run-cards-ignore-tools", CS, [('    return render(registry.get(cell["seam"]), st, tools=cfg["llm"]["tools"],',
                                         '    return render(registry.get(cell["seam"]), st, tools=not cfg["llm"]["tools"],')],
     T),
    ("P06-run-cards-wrong-facts", CS, [('    return dict(turns=cfg["quote_turns_per_period"],',
                                        '    return dict(turns=cfg["quote_turns_per_period"] + 1,')], T),
]


def main(root: str) -> int:
    root = pathlib.Path(root)
    killed = 0
    for mid, rel, edits, tests in M:
        f = root / rel
        orig = f.read_text()
        text = orig
        for a, b in edits:
            assert text.count(a) == 1, (mid, a[:60])
            text = text.replace(a, b)
        try:
            f.write_text(text)
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                f"--basetemp={os.environ.get('TMPDIR', '/tmp')}/pytest-x9-{mid}", tests],
                               cwd=root, capture_output=True, text=True)
        finally:
            f.write_text(orig)
        last = (r.stdout.strip().splitlines() or [""])[-1]
        k = r.returncode != 0
        killed += k and mid != "BASE-noop"
        print(f"| {mid} | {'KILLED' if k else 'SURVIVED'} | {last} |", flush=True)
    print(f"{killed} of {len(M) - 1} killed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
