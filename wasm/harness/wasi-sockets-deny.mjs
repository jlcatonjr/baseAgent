// wasm/harness/wasi-sockets-deny.mjs — deny-only `wasi:sockets/*` imports for an embedded-engine guest run on the
// no-op WASI stub (wasi-stub.mjs `wasiImports`).
//
// Reader: whoever maintains the in-guest comparison hosts (experiments/battery/compare_inguest_python.mjs) or the
// import policy (wasm/allowlists/component-model-guest.json, which cites this file).
//
// Why: componentize-py's CPython links the FULL WASI 0.2 set, sockets included, and jco destructures every imported
// function/resource class at instantiation; the no-op stub omits `wasi:sockets/*`, so instantiation would throw.
// These entries make the surface present while refusing every use:
//   instance-network                       -> traps (throws an Error: no network handle is ever handed out)
//   create-tcp-socket / create-udp-socket  -> err access-denied (jco: a thrown non-Error is the err payload)
//   resolve-addresses                      -> err access-denied
// Resource classes (Network, TcpSocket, UdpSocket, the datagram streams, ResolveAddressStream) are empty
// placeholders: with no instance-network and no socket constructor succeeding, none is ever instantiated.
//
// Enforcement (W1): this is Layer 5, a host decision. The component still IMPORTS these interfaces (Layer 1/2 says
// nothing about denial); the host's evidence that the denial held is a zero call count (the onCall hook).
//
// makeSocketsDeny(onCall) -> the import object; onCall("<interface>#<function>") is invoked on every denied call
// (the comparison host counts them). SOCKETS_DENY = makeSocketsDeny() with no counter.

export function makeSocketsDeny(onCall = () => {}) {
  const denyErr = (k) => () => { onCall(k); throw "access-denied"; };
  return {
    "wasi:sockets/network": { Network: class {} },
    "wasi:sockets/instance-network": {
      instanceNetwork: () => { onCall("wasi:sockets/instance-network#instanceNetwork"); throw new Error("network denied (deny-only stub)"); },
    },
    "wasi:sockets/tcp": { TcpSocket: class {} },
    "wasi:sockets/tcp-create-socket": { createTcpSocket: denyErr("wasi:sockets/tcp-create-socket#createTcpSocket") },
    "wasi:sockets/udp": { UdpSocket: class {}, IncomingDatagramStream: class {}, OutgoingDatagramStream: class {} },
    "wasi:sockets/udp-create-socket": { createUdpSocket: denyErr("wasi:sockets/udp-create-socket#createUdpSocket") },
    "wasi:sockets/ip-name-lookup": { ResolveAddressStream: class {}, resolveAddresses: denyErr("wasi:sockets/ip-name-lookup#resolveAddresses") },
  };
}

export const SOCKETS_DENY = makeSocketsDeny();
