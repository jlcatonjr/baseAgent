// deny-probe import shim (never CALLED by the probe; exists to satisfy component imports). See README.
export class View {}
export function getView() { return new View(); }
