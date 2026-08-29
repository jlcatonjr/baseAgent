#!/usr/bin/env bash
# serve/deploy/vm-fix-dns.sh — diagnose why the VM has no internet and attempt a DNS fix, so rustup +
# the wasm toolchain can be installed (unblocking the WT-memory / SV / RB1 gates). Reads the sudo
# password from $SUDO_PW (an env var — never a committed literal). Non-destructive: it only edits
# /etc/resolv.conf (backed up first) and re-tests. Nothing here changes the security posture.
set -uo pipefail
echo "=== VM connectivity diagnostic — $(uname -srm) ==="
echo "-- current resolv.conf --"; cat /etc/resolv.conf 2>/dev/null | sed 's/^/  /' || echo "  (none)"

dns_ok(){ getent hosts github.com >/dev/null 2>&1; }
raw_ok(){ python3 -c "import socket;s=socket.socket();s.settimeout(5)
try: s.connect(('1.1.1.1',443)); print('ok')
except Exception as e: print('fail')" 2>/dev/null | grep -q ok; }

echo "-- baseline --"
dns_ok && echo "  DNS: OK" || echo "  DNS: FAILS"
raw_ok && echo "  raw-IP route (1.1.1.1:443): OK  → routing works, DNS is the problem" \
        || echo "  raw-IP route: FAILS → no outbound routing at all (NAT/networking issue, not just DNS)"

if dns_ok; then
  echo "=> DNS already works — no fix needed. You can install rustup directly."
  echo "=== end ==="; exit 0
fi

if [ -z "${SUDO_PW:-}" ]; then
  echo "=> DNS is broken and SUDO_PW is not set — re-run with SUDO_PW to attempt the fix, e.g.:"
  echo '   ssh ... "SUDO_PW=<vm-password> bash -s" < serve/deploy/vm-fix-dns.sh'
  echo "=== end ==="; exit 2
fi

echo "-- attempting DNS fix (VirtualBox NAT resolver 10.0.2.3 + public fallbacks) --"
echo "$SUDO_PW" | sudo -S cp -a /etc/resolv.conf "/tmp/resolv.conf.bak.$$" 2>/dev/null && echo "  backed up resolv.conf"
echo "$SUDO_PW" | sudo -S bash -c 'printf "nameserver 10.0.2.3\nnameserver 1.1.1.1\nnameserver 8.8.8.8\n" > /etc/resolv.conf' 2>/dev/null \
  && echo "  wrote new resolv.conf" || echo "  could not write resolv.conf (sudo failed?)"

echo "-- re-test --"
if dns_ok; then
  echo "  DNS: OK NOW ✓  → the toolchain path is unblocked. Next: install rustup:"
  echo "     curl https://sh.rustup.rs -sSf | sh -s -- -y   (then: source ~/.cargo/env; rustup target add wasm32-wasip1)"
  echo "=> DNS FIXED"
else
  echo "  DNS: still failing after resolv.conf fix."
  raw_ok && echo "     (routing works but name resolution doesn't — systemd-resolved may be overwriting"\
"resolv.conf; try: sudo ln -sf /run/systemd/resolve/resolv.conf /etc/resolv.conf, or set NAT DNS in VBox)" \
          || echo "     (no outbound routing — this is a VirtualBox NAT/networking config issue on the host"\
"side; enable NAT or check the VM network adapter)"
  echo "=> DNS STILL BROKEN — likely a host-side VirtualBox NAT setting"
fi
echo "=== end ==="
