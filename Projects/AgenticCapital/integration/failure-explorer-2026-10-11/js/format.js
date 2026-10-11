// format.js: number, percentage, p-value and date formatting shared by charts.js, metrics.js and report.js.
// No dependencies; runs in the browser and in Node.
const NF = new Intl.NumberFormat("en-US");
export const fmtInt = n => NF.format(n);
export const fmtPct = p => p == null ? "–" : p === 0 ? "0%" : p < 0.0001 ? (p * 100).toPrecision(2) + "%" : p < 0.01 ? (p * 100).toFixed(3) + "%" : (p * 100).toFixed(2) + "%";
export const fmtP = p => p == null ? "–" : p < 1e-300 ? "< 1e-300" : p < 0.001 ? p.toExponential(1) : p.toFixed(3);
export const signed = (v, dp) => (v < 0 ? "−" : "+") + Math.abs(v).toFixed(dp);
export const plural = (n, one, many) => `${fmtInt(n)} ${n === 1 ? one : many}`;
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const p2 = x => String(x).padStart(2, "0");
// "9 Oct 15:57" (UTC), as d3.utcFormat("%-d %b %H:%M")
export const utc = d => `${d.getUTCDate()} ${MON[d.getUTCMonth()]} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`;
export const utcHM = d => `${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`;
export const utcIso = s => s ? utc(new Date(s)) : "–";
// "4–5 October" from unix seconds
export function daySpan(ts) {
  const v = ts.filter(x => x != null); if (!v.length) return "–";
  const A = new Date(Math.min(...v) * 1000), B = new Date(Math.max(...v) * 1000);
  return A.getUTCDate() === B.getUTCDate() && A.getUTCMonth() === B.getUTCMonth() ? `${A.getUTCDate()} ${MONTH[A.getUTCMonth()]}` : `${A.getUTCDate()}–${B.getUTCDate()} ${MONTH[B.getUTCMonth()]}`;
}
