DRV = 'Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py'
CT = 'tests/test_exp2_confirmatory.py'
M = [
 ('BASE-noop', DRV, "# ------------------------------------------------------------------------------------------------ the gates\n", "# ------------------------------------------------------------------------------------------------ the gates (baseline)\n", CT),
 ('E01-one-resume', DRV, "CONFIRMATORY_RETRIES = 3 ", "CONFIRMATORY_RETRIES = 1 ", CT),
 ('E02-no-pause', DRV, "                if k < len(pauses) and _pause(gate, pauses[k]):\n                    break", "                if False:\n                    break", CT),
 ('E03-pause-not-interruptible', DRV, "        return ev.wait(seconds) or _gate_stopped(gate)", "        time.sleep(seconds)\n        return _gate_stopped(gate)", CT),
 ('E04-drain-no-pauses', DRV, "        run_s[c] = calls_per_run * float(b) + paused", "        run_s[c] = calls_per_run * float(b)", CT),
 ('E05-sets-unlinked', DRV, "            for g in gates:\n                g.group = group", "            for g in gates:\n                pass", CT),
 ('E06-breach-always-per-set', DRV, "get('x29_adopted') is True)", "get('x29_adopted') is True or True)", CT),
 ('E07-budget-per-set', DRV, "        gates = [PilotGate(p, cap, budget=budget) for _ in range(sets)]", "        gates = [PilotGate(p, cap, budget=None) for _ in range(sets)]", CT),
 ('E08-interrupt-no-stop', DRV, "                    except BaseException as e:             # @security (1): every set stops before the join\n                        stop_all(e)\n                        raise", "                    except BaseException as e:\n                        raise", CT),
 ('E09-blocking-wait', DRV, "                        while not all(f.done() for f in futs):\n                            _wait(futs, timeout=0.5)", "                        _wait(futs)", CT),
 ('E10-fault-result-lost', DRV, "            errors[0].run_blocks_result = out            # the statuses reach the caller's summary (D3-09)", "            pass", CT),
 ('E11-sets-contiguous', DRV, "    return [bl[j::sets] for j in range(sets)]", "    return [bl[j * len(bl) // sets:(j + 1) * len(bl) // sets] for j in range(sets)]", CT),
 ('E12-level-untied', DRV, "        if isinstance(conf_w, int) and workers * sets != conf_w:", "        if False:", CT),
 ('E13-group-final-hidden', DRV, "        if g is not None and g.final is not None:\n            return 'halted'", "        if False:\n            return 'halted'", CT),
 ('E14-no-stop-event', DRV, "            self._state = 'halted'\n            self.stopped_event.set()\n        g = self.group", "            self._state = 'halted'\n        g = self.group", CT),
]
