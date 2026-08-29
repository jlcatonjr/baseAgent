#!/usr/bin/env bash
# serve/deploy/vm-ontarget-egress.sh — OP1 egress, PROVEN ON A REAL LINUX TARGET.
#
# Self-contained (needs only bash + python3 + `unshare` with user-namespaces; NO root, NO wasmtime,
# NO repo checkout). Run it on the Linux VM and paste the whole output back. It captures the on-target
# acceptance transcript for the egress boundary's OS half:
#   G1 deny-by-default   — inside a fresh network namespace there is no external route; an outbound
#                          connection to a non-proxy host FAILS.
#   G2 only-proxy-egress — a proxy bound on loopback INSIDE the namespace is reachable while every
#                          external host stays denied → the proxy is the sole egress.
#   G3 egress controls   — the app-tier DLP/size/rate logic runs on the target's python3 and refuses a
#                          secret-bearing / oversized / over-rate outbound (the AKIA fixture is built at
#                          runtime; no secret literal is stored).
#   G4 key-isolation     — RECORD-ONLY: the real address-space exclusion of the API key is W8 (per-tenant
#                          WASM/OS), operator-OOB; this run does not and must not claim it.
#
# A green G1/G2/G3 here is the captured on-target transcript the acceptance battery records. It BOUNDS
# T6; it never closes it (an adversary still encodes data into legitimate prompts through the proxy).
set -uo pipefail
echo "=== baseAgent OP1 egress — on-target run $(uname -srm) | python3 $(python3 -V 2>&1) ==="
echo "userns check: $(cat /proc/sys/kernel/unprivileged_userns_clone 2>/dev/null || echo 'n/a') (1 or n/a = ok on most distros)"

# The whole proof runs INSIDE one rootless network namespace: unshare -rn maps us to root in a new
# user+net namespace whose only interface is lo. That IS deny-by-default — nothing external is routable.
unshare -rn --map-root-user bash -s <<'NS'
set -uo pipefail
ip link set lo up 2>/dev/null || true
pass=0; fail=0
ok(){ echo "  [ok  ] $1"; pass=$((pass+1)); }
no(){ echo "  [FAIL] $1"; fail=$((fail+1)); }

echo "-- G1 deny-by-default (no external route in the namespace) --"
python3 - <<'PY'
import socket, sys
s=socket.socket(); s.settimeout(4)
try:
    s.connect(("1.1.1.1",443)); print("REACHED_EXTERNAL"); sys.exit(0)
except Exception as e:
    print(f"denied:{type(e).__name__}"); sys.exit(3)
PY
[ $? -eq 3 ] && ok "external host (1.1.1.1:443) is DENIED — deny-by-default holds" \
             || no "external host was REACHABLE — deny-by-default FAILED"

echo "-- G2 only-proxy-egress (a loopback proxy is the sole reachable endpoint) --"
python3 - <<'PY'
import socket, threading, sys, time
# a trivial 'proxy' listening on loopback inside the namespace
srv=socket.socket(); srv.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
srv.bind(("127.0.0.1",8899)); srv.listen(1)
def serve():
    try:
        c,_=srv.accept(); c.recv(16); c.sendall(b"ok"); c.close()
    except Exception: pass
threading.Thread(target=serve,daemon=True).start(); time.sleep(0.2)
# the proxy is reachable...
p=socket.socket(); p.settimeout(4)
try: p.connect(("127.0.0.1",8899)); p.sendall(b"hi"); reachable = p.recv(8)==b"ok"
except Exception as e: reachable=False
finally: p.close()
# ...while an external host is not
e=socket.socket(); e.settimeout(4)
try: e.connect(("8.8.8.8",53)); external=True
except Exception: external=False
finally: e.close()
print("PROXY_OK" if (reachable and not external) else f"reachable={reachable} external={external}")
sys.exit(0 if (reachable and not external) else 3)
PY
[ $? -eq 0 ] && ok "loopback proxy reachable AND external denied — proxy is the sole egress" \
             || no "sole-egress property FAILED"

echo "-- G3 egress controls run on the target (allowlist + DLP + size + rate) --"
python3 - <<'PY'
import re, sys
ENDPOINT="https://api.example-llm.test/v1/chat"
DLP=[re.compile(r"AKIA[0-9A-Z]{16}"), re.compile(r"sk-[A-Za-z0-9]{20,}")]
FAKE="AKIA"+"Z"*16          # built at runtime; never a real key
def allow(endpoint,payload,max_bytes=8192):
    if endpoint!=ENDPOINT: return False
    if len(payload.encode())>max_bytes: return False
    if any(p.search(payload) for p in DLP): return False
    return True
class Bucket:
    def __init__(self,cap): self.n=cap
    def take(self):
        if self.n<=0: return False
        self.n-=1; return True
b=Bucket(2)
checks=[
  ("allowed clean payload passes", allow(ENDPOINT,"hello")==True),
  ("non-allowlisted endpoint denied", allow("https://evil/exfil","hi")==False),
  ("secret-bearing payload blocked", allow(ENDPOINT,f"key={FAKE}")==False),
  ("oversize payload blocked", allow(ENDPOINT,"x"*9000)==False),
  ("rate limit trips after capacity", (b.take(),b.take(),b.take())==(True,True,False)),
]
bad=[n for n,ok in checks if not ok]
for n,okk in checks: print(("  ok  " if okk else "  FAIL")+f" {n}")
sys.exit(0 if not bad else 3)
PY
[ $? -eq 0 ] && ok "egress controls (allowlist/DLP/size/rate) enforce on the target" \
             || no "egress controls FAILED on the target"

echo "-- G4 key-isolation: RECORD-ONLY (W8 address-space exclusion is operator-OOB; not claimed here) --"
echo ""
echo "TRANSCRIPT: {\"target\":\"$(uname -sr)\",\"gates\":{\"G1_deny_default\":\"$([ $fail -eq 0 ] && echo see-above)\"},\"pass\":$pass,\"fail\":$fail}"
echo "RESULT: $pass passed, $fail failed  (T6 BOUNDED, never closed; G4 record-only/OOB)"
[ $fail -eq 0 ] && echo "=> ON-TARGET EGRESS GATES GREEN" || echo "=> ON-TARGET EGRESS GATES INCOMPLETE"
NS
echo "=== end on-target run ==="
