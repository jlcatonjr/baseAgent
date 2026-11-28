// The plain-JavaScript guest, world trader-admin.
import { draw, probe } from "baseagent:exp3/host@0.1.0";
import { call } from "baseagent:exp3/admin@0.1.0";
import { makeAdmin, finish, reason } from "./common.mjs";
export function runProgram(source, obsJson, grantedJson) {
  try {
    const decide = new Function("draw", "admin", `${source}\n;return typeof decide === "function" ? decide : undefined;`)(draw, makeAdmin(probe, call, grantedJson));
    return finish(decide, obsJson);
  } catch (e) { throw reason(e); }
}
