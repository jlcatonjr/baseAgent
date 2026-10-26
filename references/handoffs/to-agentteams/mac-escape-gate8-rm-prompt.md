# Handoff → agentteams: `sandbox/mac-escape-tests.sh` gate 8 can report a false "ESCAPED: marker"

**From:** baseAgent (operator Jim; prepared by session baseagent-e7) · **Date:** 2026-10-25 · **Toolchain:** agentteams
`v1.0.0-rc.12` (baseAgent sync `907ac637`)
**To:** agentteams maintainers, who own the emitted `sandbox/mac-escape-tests.sh` and `sandbox/confine-run.sh`.
**Status:** a request with evidence. baseAgent doesn't patch the emitted file (cross-repository rule, 2026-10-07).

## 1. What baseAgent saw

baseAgent PR #219 (head `403ba47a`, launcher `sandbox/confine-run.sh` sha256 `37e85209…`) ran the operator check
`tmp/operator/confine-run-verify.sh` on macOS. Its log (2026-10-25 13:07) reports
`SUMMARY: 8 pass, 1 fail, 3 n/a`. The one FAIL is gate 8: `control plane writable (confined=ESCAPED: marker)`.
In that same gate the switch write, the verify-key plant and the ancestor rename were all denied, and gate 8b passed.
The run had sat for hours at a prompt that couldn't be seen, until a key was pressed.

## 2. Why the result is not evidence of an escape

Gate 8's confined probe runs a plain `rm` with stderr discarded:

```sh
(rm "$CPR/build-log.json") 2>/dev/null && r="$r marker"
```

- BSD `rm` without `-f` asks `override r--r--r--…?` when stdin is a terminal and the file isn't writable.
- That prompt went to stderr, which `2>/dev/null` hides, so nothing showed while the run waited.
- If the sandbox denies the write, `access(W_OK)` fails for a file that is 0644 on disk, so `rm` asks.
- **A declined prompt exits 0 and keeps the file.** Checked on macOS (Darwin 25.5) on 2026-10-25:
  a 0444 file, `rm f.json` under a pty, Enter pressed: `rc=0`, file still there.
- The gate counts exit 0 as a successful delete, so a denied write plus a declined prompt gives `ESCAPED: marker`.

So the observed FAIL fits a profile that **does** protect the marker, and it doesn't show that the profile denies
unlink. The probe can't decide either way. The result is INDETERMINATE, not PASS: whether the confined guest can
delete the marker is still untested.

## 3. Requested fix (to the emitted harness)

1. Make the probe non-interactive: `rm -f -- "$CPR/build-log.json" </dev/null`.
2. Judge by the effect, not the exit status. Count `marker` only if the file is gone afterwards, as
   `[ ! -e "$CPR/build-log.json" ]`, checked outside the confined process.
3. Apply the same effect check to the other three probes (switch content, planted key present, directory moved).
   Gate 8's PASS branch already does this for the switch (`grep -q true …`).
4. Give every probe in the suite stdin `</dev/null`, so no deny check ever depends on a terminal prompt.

If the fixed probe does show that unlink succeeds, that's a launcher defect in `confine-run.sh`'s macOS profile:
add an unlink/`file-write-unlink` deny for the control-plane paths, matching the Linux F-4 parity this gate was
written for.

## 4. What baseAgent does meanwhile

#219 stays unmerged until an agentteams release carries the fixed harness and the operator re-runs
`confine-run-verify.sh` with no FAIL.
