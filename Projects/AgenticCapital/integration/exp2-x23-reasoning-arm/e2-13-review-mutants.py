import runpy, os
DRV = 'Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py'
CT = 'tests/test_exp2_confirmatory.py'
M = list(runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'e2-13-mutants.py'))['M']) + [
 ('R01-drain-max', DRV, "    return (blocks_in_flight * sum(run_s.values()) / workers + max(run_s.values())) / 3600",
  "    return max(max(run_s.values()), blocks_in_flight * sum(run_s.values()) / workers) / 3600", CT),
 ('R02-no-watchdog', DRV, "                    gate.check_deadline(waiting=bool(queue))",
  "                    pass", CT),
 ('R03-pilot-no-settle-halt', DRV, "            if usd > wc + SP.CAP_SLACK:", "            if False:", CT),
 ('R04-pilot-estimate-abandoned', DRV, "        effs = [eff(b) for b in todo if ran['status'].get(b) == 'closed' and eff(b) is not None]",
  "        effs = [eff(b) for b in todo if eff(b) is not None]", CT),
 ('R05-pilot-no-restart-check', DRV, "        if prior is not None and rec['approval'].get('resume_after_stop') != prior['sha256']:", "        if False:", CT),
 ('R06-resume-breach-unrecorded', DRV, "        if how != 'recorded':                                 # the PI's review (4)", "        if False:  #", CT),
 ('R07-late-at-processing', DRV, "                        stopped = b in late_blocks             # a block in flight at a full stop counts for no family",
  "                        stopped = _gate_stopped(gate)", CT),
 ('R08-comparison-union', DRV, "sorted(set(complete[a]) & set(complete[b]))", "sorted(set().union(*complete.values()))", CT),
 ('R09-summaries-overwritten', DRV, "    with open(jd / 'summaries.jsonl', 'a') as f:", "    with open(jd / 'summaries.jsonl', 'w') as f:", CT),
 ('R10-counts-from-gate', DRV, "                   halts_by_cell=gate.halts_by_cell(jd), complete=complete,\n                           comparison_blocks",
  "                   halts_by_cell={k.split('/')[1]: {'reasoning-breach': 1} for k in gate.breached}, complete=complete,\n                           comparison_blocks", CT),
 ('R11-late-ignored', DRV, "                    if late:\n                        late_blocks.add(b)", "                    if False:\n                        late_blocks.add(b)", CT),
 ('R12-run-end-no-deadline', DRV, "        with self.lock:\n            self.check_deadline()\n            self.active -= 1", "        with self.lock:\n            self.active -= 1", CT),
 ('R13-deadline-ignores-idle', DRV, "                    and (self.active > 0 or waiting):", "                    and True:", CT),
 ('R14-pilot-forgets-earlier', DRV, "                closed[c].update({str(b): v for b, v in by_block.items() if int(b) in skipped})", "                pass", CT),
 ('R15-census-narrow-catch', DRV, "                st = self._journal_stop(recs)\n                cell = self._journal_cell(recs)\n            except Exception:", "                st = self._journal_stop(recs)\n                cell = self._journal_cell(recs)\n            except (ValueError, KeyError):", CT),
 ('R16-pilot-summary-only-on-success', DRV, "        except BaseException as e:                         # @security (2): a fault or an interrupt is a recorded stop\n            stop = gate.final or f'{type(e).__name__}: {e}'\n            raise\n        finally:\n            summary", "        except BaseException as e:\n            raise\n        else:\n            summary", CT),
 ('C05b-no-deadline', DRV, "            if self.state == 'draining' and self.drain_deadline is not None and time.time() > self.drain_deadline \\\n", "            if False and \\\n", CT),
 ('R04b-pilot-estimate-abandoned', DRV, "        effs = [closed[cell][str(b)] for b in p['blocks'] if str(b) in closed[cell]]", "        effs = [closed[cell][str(b)] for b in p['blocks'] if str(b) in closed[cell]] + [eff(b, cell) for b in todo if ran['status'].get(b) == 'abandoned' and eff(b, cell) is not None]", CT),
 ('R10b-counts-from-gate', DRV, "                           halts_by_cell=gate.halts_by_cell(jd), runs_by_cell=gate.runs_by_cell(jd),\n                           complete=complete", "                           halts_by_cell={k.split('/')[1]: {'reasoning-breach': 1} for k in gate.breached}, runs_by_cell=gate.runs_by_cell(jd),\n                           complete=complete", CT),
]
M = [m for m in M if m[0] not in ('C05-no-deadline', 'R04-pilot-estimate-abandoned', 'R10-counts-from-gate')]
M = [('BASE-noop', DRV, "# ------------------------------------------------------------------------------------------------ the gates\n", "# ------------------------------------------------------------------------------------------------ the gates (baseline)\n", CT)] + M
