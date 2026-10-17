#!/usr/bin/env bash
# D64 tripwires: OSV advisories and PyPI yanks for the two cooldown releases that sat in the 2026-10-16 signing
# install. Due 2026-10-18 (rpds-py 2026.9.1) and 2026-10-23 (pycparser 3.11). Read-only; no key involved.
# Exit 0 = clean; exit 3 = TRIPPED (rotate jim-operator-2026-10 and re-sign every row it signed); exit 1 = check failed.
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
/usr/bin/python3 -I - <<'PY'
import json, sys, urllib.request
tripped = False
for name, ver in [("rpds-py", "2026.9.1"), ("pycparser", "3.11")]:
    try:
        d = json.load(urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{ver}/json", timeout=30))
        yanked = any(u.get("yanked") for u in d["urls"])
        reason = "; ".join(sorted({u.get("yanked_reason") or "" for u in d["urls"] if u.get("yanked")}))
        q = json.dumps({"package": {"name": name, "ecosystem": "PyPI"}, "version": ver}).encode()
        o = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://api.osv.dev/v1/query", q, {"Content-Type": "application/json"}), timeout=30))
        vulns = [v["id"] for v in o.get("vulns", [])]
    except Exception as e:
        print(f"CHECK FAILED for {name} {ver}: {e}"); sys.exit(1)
    bad = yanked or bool(vulns)
    tripped |= bad
    print(f"{name} {ver}: yanked={yanked}{' ('+reason+')' if reason else ''} osv={vulns or 'none'} -> {'TRIPPED' if bad else 'clean'}")
sys.exit(3 if tripped else 0)
PY
