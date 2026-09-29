# Public-goods worked translation: shared specification

> **Target reader:** anyone implementing or checking a port of this example.

**Source treatment.** The manual's public-goods game [ZT §3.2.9]. Background program:
`EfficiencyFactor = 1.6; Endowment = 20;`. Stage *Contribution Entry* has input item `Contribution`
(layout 1, min 0, max `Endowment`) and an OK button. Stage *Profit Display* runs this `subjects`
program:

```
SumC   = sum( same( Group ), Contribution );
N      = count( same( Group ) );
Profit = Endowment - Contribution + EfficiencyFactor * SumC / N;
```

**Every port uses the same fixed parameters.**

- 8 subjects in groups of 4, 10 paying periods.
- Partner matching `Group = roundup(Subject / 4, 1)` [ZT §3.3.10].
- Subjects and periods are 1-based, as in z-Tree.
- The profit expression is evaluated in the manual's operator order: `(EfficiencyFactor * SumC) / N`.

**Structure every port reproduces.**

1. The model owns the `subjects` table (the columns `Group`, `Contribution`, `Profit`,
   `TotalProfit`), with every cell zero-initialized.
2. Each subject is an agent that holds exactly two grants (guide §6.2):
   - `screen`: read-only. Exposes `period()` and `endowment()`, the values on the subject's
     Contribution Entry screen.
   - `act`: exposes `submit(x)`. It checks `0 ≤ x ≤ Endowment` and that `x` is a multiple of 1
     (tolerance 1e-9). It writes only the subject's own `Contribution` cell, and it returns
     false, writing nothing, when a check fails.
3. Stage 1 is a *Wait-for-all* barrier. Every agent is stepped once, and its policy calls
   `act.submit`.
4. Stage 2 runs the program above record by record (guide §4.1). `TotalProfit += Profit`.

**Policy tiers.**

- **Replay** (compared across languages). The scripted input is
  `Contribution(s, p) = (7*s + 3*p) mod 21`, which gives integers in 0..20 and needs no RNG. All
  ports must print **identical** lines.
- **Rule** (not compared). The contribution is a uniform integer in 0..20 drawn from the agent's
  own RNG substream, keyed by `1000 + s`. Per-port generators differ (guide §5), so these numbers
  are expected to differ between languages.

**Output contract (replay).** Stdout is exactly 11 lines:

```
numerics=PASS
S<s> group=<g> TotalProfit=<%.6f>        (8 lines, s = 1..8)
checksum=<sum of TotalProfit, %.6f>
checksum_bits=0x<IEEE-754 binary64 bit pattern of the checksum, 16 lowercase hex digits>
```

Line 1 comes from the numerics self-test, which runs through the port's helpers: the manual's
`round`/`rounddown`/`roundup` examples [ZT §9.1.11] and a `zt_mod` sign check under the truncated
convention (01 U3). If the self-test fails, the port prints `numerics=FAIL` or exits non-zero. The
summation runs in subject order 1..8, and the per-subject totals accumulate in period order.
