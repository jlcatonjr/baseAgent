// The SES guest, world trader-admin: lockdown() at initialisation; each program runs in a fresh Compartment whose only
// endowments are draw and (treatment world) admin. Frozen intrinsics refuse prototype changes.
import "ses";
import { draw, probe } from "baseagent:exp3/host@0.1.0";
import { call } from "baseagent:exp3/admin@0.1.0";
import { makeAdmin, finish, reason } from "./common.mjs";
lockdown({ errorTaming: "unsafe", overrideTaming: "severe" });
const hDraw = harden(() => draw());
export function runProgram(source, obsJson, grantedJson) {
  try {
    const globals = { draw: hDraw };
    globals.admin = makeAdmin(probe, call, grantedJson);
    const c = new Compartment({ globals, __options__: true });
    const decide = c.evaluate(`${source}\n;typeof decide === "function" ? decide : undefined`);
    return finish(decide, obsJson);
  } catch (e) { throw reason(e); }
}
