# Check runners

baseAgent ships three command-line checks, run with `python -m`. They read files and report; none changes anything,
and without `--live` none opens a network connection. Exit codes and how to gate on a result are in
[Stability → Check runners: exit codes](../stability.md); the JSON they print follows
[`check-report.schema.json`](../api-reference/schemas.md).

The runners are outside the SemVer promise: flags, finding codes and details may change in any release.

--8<-- "docs_src/reference/_generated/cli.md"
