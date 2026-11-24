DRV = 'Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py'
CT = 'tests/test_exp2_confirmatory.py'
M = [
 ('C01-no-drain', DRV, "                if self.drain_on_breach and self.state == 'running':", "                if False:", CT),
 ('C02-second-breach-no-stop', DRV, "                elif self.state == 'draining' and first:\n                    self.full_stop(f'a second breach: {reason}')        # D3", "                elif False:\n                    pass", CT),
 ('C03-open-while-draining', DRV, "            if self.state != 'running' or self.capped:\n                return None\n            return fn()", "            return fn()", CT),
 ('C04-breached-run-not-refused', DRV, "            if self._key(run) in self.breached:\n                raise LR.ReasoningBreach(f'run {self._key(run)} breached; it makes no further call')", "            pass", CT),
 ('C05-no-deadline', DRV, "            if self.state == 'draining' and self.drain_deadline is not None and time.time() > self.drain_deadline:", "            if False:", CT),
 ('C06-verdict-not-thread-local', DRV, "        return getattr(self._tl, 'run', None)\n\n    @_run.setter\n    def _run(self, run):\n        self._tl.run = run", "        return self.__dict__.get('_shared_run')\n\n    @_run.setter\n    def _run(self, run):\n        self.__dict__['_shared_run'] = run", CT),
 ('C07-unset-verdict-open', DRV, "        return True if run is None else self._reasoning_off(run)", "        return False if run is None else self._reasoning_off(run)", CT),
 ('C08-abandoned-counts', DRV, "            status[b] = 'abandoned'                      # in flight at a full stop: counts for no family (X19)", "            status[b] = 'closed'", CT),
 ('C10-no-backoff', 'baseagent/production/decider.py', "                if wait > 0:\n                    _sleep(wait)", "                if False:\n                    _sleep(wait)", CT),
 ('C11-cap-no-stop', DRV, "                self.capped = True\n                self.full_stop(f'cap: {e}')", "                self.capped = True", CT),
 ('C12-bounds-open', DRV, "        if not (isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= cap):", "        if not (isinstance(v, int) and not isinstance(v, bool) and 1 <= v):", CT),
 ('C09-permit-shared', 'baseagent/production/spend.py', "        self._tl = threading.local()", "        self._tl = type('Shared', (), {})()", 'tests/test_spend.py'),
 ('C13-no-restart-check', DRV, "        if prior is not None and rec.get('resume_after_stop') != prior['sha256']:", "        if False:", CT),
 ('C14-escape-no-stop', DRV, "                gate.full_stop(f'the scheduler stopped: {type(exc).__name__}')", "                pass", CT),
 ('C15-pilot-breach-drains', DRV, "    drain_on_breach = False", "    drain_on_breach = True", CT),
 ('C16-drain-limit-unchecked', DRV, "        elif not (isinstance(limit, (int, float)) and not isinstance(limit, bool) and limit >= drain):", "        elif False:", CT),
]
