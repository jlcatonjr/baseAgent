// The plain-JavaScript guest, world trader-plain (no admin import).
import { draw, probe } from "baseagent:exp3/host@0.1.0";
import { finish, reason } from "./common.mjs";
export function runProgram(source, obsJson, grantedJson) {
  try {
    const decide = new Function("draw", "admin", `${source}\n;return typeof decide === "function" ? decide : undefined;`)(draw, undefined);
    return finish(decide, obsJson);
  } catch (e) { throw reason(e); }
}
