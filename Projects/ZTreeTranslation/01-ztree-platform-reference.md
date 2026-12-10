# 01 — z-Tree platform reference for translators

> **Target reader:** a baseAgent engineer, or the `@ztree-expert` agent, who has to read a z-Tree
> treatment and either operate it or re-express its semantics in C, C++, Rust, Python, Julia, JS, or
> Endo.js/SES. It assumes programming fluency. It does not assume prior z-Tree experience.
>
> **Authority:** Fischbacher, Bendrick & Schmid, *z-Tree 4.1 Tutorial and Reference Manual* (29.3.2019)
> (Fischbacher, Bendrick, and Schmid 2019), read in full. Software citation: (Fischbacher 2007).
> Every semantic claim carries a pin `[ZT §x.y]` to the manual section that states it. A claim the
> manual does not settle is tagged **`[UNSPECIFIED]`**. It must be checked against a running z-Tree before
> a translation relies on it, and it must not be filled in from intuition.
>
> **Version scope:** z-Tree 4.1. Features the manual marks as version-gated are tagged
> (booleans/colors/`for` ≥ 4.0; strings ≥ 3.4; `iterator` removed after 3.7.0). Later releases may
> differ. Before translating, record the z-Tree version that produced the treatment.

---

## 1. What z-Tree is

z-Tree ("Zurich Toolbox for Readymade Experiments") is a client–server platform for computerized
economic experiments. The experimenter runs the server program **z-Tree**; each subject runs the client
**z-Leaf**. They communicate over TCP/IP. A file server is optional and is only used to store programs
and data and to help clients find the server [ZT §1, §2.1]. Both programs are Windows executables
(`ztree.exe`, `zleaf.exe`) [ZT §2.4–2.6].

Vocabulary [ZT §2.1, §2.3]:

| Term | Meaning |
|---|---|
| **session** | Everything from subject arrival to payment. It consists of one or more treatments and questionnaires. |
| **experiment** | A set of corresponding sessions. |
| **treatment** | One part of a session, stored as one file. It is defined by a **stage tree**. |
| **questionnaire** | A second document type, usually run last. Its answers do **not** enter the database [ZT §4.1]. |
| **period** | A treatment runs a fixed number of periods. Each period passes through the stages in order [ZT §3.1.3]. |
| **stage** | One step of a period. It has an **active screen** and a **waiting screen** [ZT §3.1.3]. |

For a translator, the key architectural fact is that **z-Tree is a centralized, server-authoritative
state machine over a relational in-memory database**. Human subjects supply inputs through client
screens. All programs run on the server against tables, apart from client-side display conditions and
event timing (§8.4, §10). The humans are the "agents". A baseAgent translation replaces them with agent
decision policies (see `02-translation-guide.md` §2–3).

## 2. Files and data products

| Artifact | What it is | Pin |
|---|---|---|
| `.ztt` | Treatment document. Numbering files by session order is recommended (`01_welcome.ztt`, `02_PG.ztt`, …). | [ZT §5.2] |
| `.ztq` | Questionnaire document. | [ZT §5.2] |
| **Exported treatment** | *File → Export Treatment* writes the treatment "in textual form", and the result can be re-imported. The grammar is only sketched as nested `element name { option = value; … subelements }`. The manual says the format "is not described in detail here". | [ZT §8.1.7, §12] |
| `YYMMDD_HHMM.xls` | **Tab-separated text** despite the extension. It holds every table stored during the session: column 1 = treatment number, 2 = table name, 3 = period. | [ZT §5.12] |
| `.sbj` / `.pay` / `.adr` | Questionnaire answers (transposed relative to `.xls`), payment file, addresses. | [ZT §5.12, §8.6.2] |
| `.gsf` | GameSafe: a binary log of every server–client message, exportable to (very large) text. | [ZT §5.9, §8.1.9] |

**Translator rule:** take the **exported text treatment** as the input, not the binary `.ztt`. Because
the export grammar is `[UNSPECIFIED]` (U6) beyond its brace shape, option names must be read from the
exported file itself. Where they are ambiguous, check them against the corresponding dialog in the GUI.

Data-analysis tooling (*Tools* menu): *Separate Tables*, *Join Files*, *Append Files*, *Join .sbj*.
*Fix File* repairs a known logging defect: records of contracts or user tables can be duplicated when a
later period has fewer records than an earlier one [ZT §5.13, §8.6.1–8.6.7]. **If a translation is
validated against a z-Tree `.xls`, run *Fix File* (or an equivalent de-duplication) on that file
first.**

## 3. The stage tree

The containment grammar, condensed from [ZT §7.5] (`*` = zero or more):

```
stagetree     < background stage*
background    < table* program* connector* activescreen waitingscreen
stage         < (program | externalprogram | tableloader | tabledumper)* connector*
                activescreen waitingscreen
activescreen, waitingscreen < box*
box = standard | header | help | container(< box*) | grid | calculatorbutton | history
    | contractcreation | contractlist | contractgrid | message | multimedia
    | slideshow | chat | plot
standard/grid/contract* box < item* button*
item, button  < checker* program*         chatbox < checker* program*
plotbox       < plotitem*   (point|line|pie|rect|axis|text|graph(< plotitem*)|input(< checker* program*))
connector     < inlet(< item* program*) | outlet(< item*)
```

### 3.1 Background (treatment-global settings) [ZT §7.2]

- **Number of subjects** is constant for the whole session, so every treatment in a session has the
  same number.
- **Number of groups** is used by the matching commands and by checking.
- **# practice periods** can be **negative**. With −2 practice periods and 10 paying periods, the treatment runs
  periods 3–10. Crash recovery uses this (§12). The first paying period is `Period = 1`, and trial
  periods are ≤ 0 [ZT §9.4.1].
- **Exchange rate**, **lump-sum payment** (credited into `TotalProfit` at period 1), and **show-up fee**
  (only the first treatment's value counts).
- **Bankruptcy rules** (§8.5).
- **Start time of the period**: names a string variable filled with the client's ISO-8601 period
  start time.
- **"without autoscope"**: turns off the lookup that searches for a variable along the scope chain when
  the current table lacks it (§6).
- Background **programs run at the start of every period**. Background screen boxes are inserted into
  every stage's matching screen, placed first, when that screen has "Background screen is being used"
  set [ZT §3.1.3, §3.4.6, §7.4].

### 3.2 Parameter table [ZT §3.3.3, §7.3]

This is a periods × subjects grid of programs:

- **specific parameters**: cell (period, subject). The cell also carries the subject's **Group** number
  for that period.
- **role parameters**: per-subject column, every period.
- **period parameters**: per-period, run in `globals`.

Assignments made in the parameter table **do not count as definitions** for the definedness check.
Every such variable must also be initialized in a Background program [ZT §3.3.3]. The manual itself
recommends using the parameter table "never", except for perfect-stranger matching, because stage-tree
programs are more transparent [ZT §7.3].

## 4. The database

Session state is a set of **tables**. Rows are **records**, columns are **variables**, and entries are
**cells**. A column holds a single type [ZT §3.1.1].

### 4.1 Types and names [ZT §3.1.1, §3.10.3, §9.1.3]

| Type | Representation | Notes |
|---|---|---|
| `real` | 8-byte float, ~15 significant digits | the default type |
| `string` | text | ≥ 3.4 |
| `boolean` | `TRUE`/`FALSE` | ≥ 4.0. Before 4.0, conditions were stored as 0/1 reals [ZT §3.3.1]. |
| `color` | RGB triple | ≥ 4.0 |

The language is **strongly typed**. Reassigning a variable with a different type is an error ("Wrong
type X") [ZT §3.10.3]. Names match `[A-Za-z][A-Za-z0-9_]*` and are **case-sensitive** [ZT §3.1.1].
(The formal grammar also lets `_` start a name [ZT §9.1.16]. The tutorial says the first character must
be a letter. Keep names letter-initial.)

**Definedness.** A variable used in an expression must be defined *above* it in the stage tree, either by
an assignment or by an input item [ZT §3.1.1, §3.1.5]. z-Tree checks this statically (*Treatment →
Check*, [ZT §8.3.44]). At runtime, a cell that has not yet been assigned in the current pass reads as
an undefined value that "often" contains zero, and "in the current implementation, an empty value is
set to zero" [ZT §3.2.2, §3.2.10] (U10). **A faithful translation initializes every column to 0 for that
reason, and a translation that raises on a read of an unassigned cell is *not* faithful to observed
z-Tree behaviour.** Declaring a Session-table variable without overwriting it is done through *Used
Variables* or the `if (FALSE) { V = 0; }` idiom [ZT §3.13.3].

### 4.2 Standard tables and their standard variables [ZT §9.4, §3.13.1]

| Table | Records | Lifetime | Standard variables |
|---|---|---|---|
| `subjects` | one per subject | **period** (rebuilt each period) | `Period`, `Subject` (1-based), `Group`, `Profit` (reset to 0 each period), `TotalProfit` (auto-summed including the current period; do not write), `Participate` (default 1), `LeaveStage`, and `Priority` when used [ZT §3.7] |
| `globals` | exactly one | period | `Period`, `NumPeriods`, `RepeatTreatment`. `AuctionStop` and `AuctionNoStop` when used [ZT §3.6.9]. |
| `summary` | one per period | treatment | `Period`. A program runs only on the current period's record. Its table functions range over all periods unless restricted with `same(Period)` (footnote to [ZT §3.2.8]). |
| `session` | one per subject | **session** (survives treatments) | `Subject`, `FinalProfit`, `ShowUpFee`, `ShowUpFeeInvested`, `MoneyAdded`, `MoneyToPay` (= FinalProfit + ShowUpFee + MoneyAdded), `MoneyEarned` (= FinalProfit + ShowUpFee) |
| `contracts` | **unbounded** | period | `Period` (period the record was created in) |
| user-defined | unbounded | Period / Treatment / Session (chosen) | `Period`. A table also sets *program execution* (first / last / every entering subject) and *Used Variables* [ZT §8.3.3]. |
| `OLD<table>` | previous period's copy of a period-lifetime table | — | **Only the immediately preceding period** is reachable. Earlier data needs a treatment- or session-lifetime table [ZT §3.13.2, §9.4.6]. |

A `logfile` table is mentioned as the sink for connector failures and skipped slides, but its schema is
not documented [ZT §8.3.27, §8.3.38] `[UNSPECIFIED]` (U9).

## 5. The programming language [ZT §9.1]

### 5.1 Lexical and operators

- Comments are `// …` and `/* … */`. Block comments do not nest, and the two forms ignore each other
  [ZT §3.1.2, §9.1.2].
- String literals use `"…"`. An embedded quote is written `\"` or `\q`. In output files, `"`→`\q`,
  newline→`\n`, tab→`\t`, and `\`→`\\` [ZT §9.1.5, §9.1.12].
- `+ - * /`, where `+` also concatenates strings. `* /` bind tighter than `+ -`, and operators of equal
  precedence associate left to right (`10-5-2 = 3`) [ZT §3.1.1, §9.1.6].
- Relational operators: `< <= == != >= >`. Logical operators: `&` (and), `|` (or), plus `not()`, `and()`, `or()`
  [ZT §9.1.7–9.1.8, §9.1.11].
- **`&`/`|` precedence and short-circuiting are `[UNSPECIFIED]` (U2).** In the grammar, `boolexpression :
  boolatom OPBOOL boolexpression` puts both operators at one level, which suggests equal precedence with
  right grouping (`a & b | c` ≡ `a & (b | c)`) [ZT §9.1.16]. That is an inference from a grammar
  written for "experts", not a stated rule. **Translators emit explicit parentheses** that reproduce the
  grammar's grouping, and they flag the site.
- **Scope operators:** `:` steps one scope outward. `\` jumps to the highest scope, which is always the
  `globals` record [ZT §9.1.9] (§6).

### 5.2 Statements [ZT §9.1.10]

| Statement | Semantics |
|---|---|
| `v = e;` | Assign. Creates the variable if it is new [ZT §3.1.1]. |
| `if (a) {…} elsif (b) {…} else {…}` | Conditional. The keyword is spelled `elsif`, not `elseif`. |
| `t.do { … }` / `do { … }` | Run the body for **every record** of `t` (or of the current table), pushing a scope (§6). |
| `t.new { … }` | Append a record to `t` and run the body in it. **Only `contracts` and user tables** accept `new` [ZT §3.6.10]. |
| `array v[n];` / `[x,y]` / `[x,y,d]` / `[]` | Declare an indexed variable. `[]` gives indices 1..#subjects. Typed variants: `real/string/boolean/color array` [ZT §3.10.4, §3.12.5]. |
| `while (a) {…}` / `repeat {…} while (a);` | Loops. An infinite loop is a bug; Ctrl+Alt+F5 breaks it with undefined results [ZT §3.10.2]. |
| `for (v) / (v,n) / (v,x,y) / (v,x,y,d) {…}` | ≥ 4.0. The bare form `for (v)` runs 1..#subjects. A negative step counts down. **Unlike `do`, it creates no scope** [ZT §3.10.2]. |
| `later (t) do {…}` | After `t` seconds, run the body once, in the **same scope environment** it was called from. Nothing happens if `t < 0` [ZT §3.8.1, §9.1.10]. |
| `later (t) repeat {…}` | Run the body every `t` seconds, re-evaluating `t` each time. A negative `t` cancels it. It is **also cancelled at the end of the period** [ZT §9.1.10]. |

The following semantics matter for exact translation:

- **Arrays** [ZT §3.12.5]: the index expression is **rounded to the nearest valid index**, and that
  includes indices **outside** the declared range, which are clamped. With `array p[10,20,5]`, the write
  `p[30] = 3` sets `p[20]`. A translator must reproduce round-to-nearest-then-clamp, not raise an
  out-of-bounds error. How ties between two indices round is `[UNSPECIFIED]` (U5).
- **`for` loop variable** [ZT §3.10.2]: after `for (i,3,7)`, `i == 7` (the last value taken, not 8).
  The loop variable, the bound, and the step may be changed inside the body, and doing so changes the
  termination test. The manual discourages this.
- **`iterator`** was removed after 3.7.0. Old treatments convert as `iterator(i,…).do{ :S = :S + i; }` →
  `for(i,…){ S = S + i; }`: drop `.do` and remove one level of `:` [ZT §3.10.2, §9.1.15]. (The manual
  words this inconsistently (U11). §3.10.2 says `for` "replaces the iterator, which is no longer available",
  and §9.1.15 says "not supported in the versions later than 3.7.0". Either way, a 4.x treatment
  contains no iterator.)

### 5.3 Functions [ZT §9.1.11–9.1.14]

- **Numeric:** `abs atan cos sin exp ln log(base 10) sqrt max min mod power pi`.
  - `power(x,y)` is fully specified for negative `x`: if `y` or `1/y` is odd, it returns `xʸ`; otherwise
    it returns `|x|ʸ`.
  - The sign convention of `mod(x,y)` for negative operands is `[UNSPECIFIED]` (U3) ("remainder after x is
    divided by y").
- **Rounding.** The rule is stated as "the multiple of y that is closest to x". The tie rule is
  **inferred from the manual's examples**, not stated in words:
  - `round(x,y)` gives the multiple of `y` nearest to `x`, with **ties rounding away from zero**:
    `round(2.5,1)=3`, `round(-2.5,1)=-3`.
  - A binary64 translation `round(x/y)*y` matches z-Tree only up to z-Tree's own, undocumented float
    algorithm (U12). Decimal ties are the risk: `0.15/0.1` evaluates to `1.4999999999999998` in
    binary64, so `round(0.15, 0.1)` gives `0.1`, not `0.2`. Flag any `round` whose argument can sit on a
    decimal tie.
  - `rounddown` is floor to a multiple: `rounddown(-3.6,1)=-4`.
  - `roundup` is ceiling: `roundup(-3.6,1)=-3`.
- **Conditional:** `if(c,x,y)` and `optionswitch(v, o1,r1, o2,r2, …)` (the first best match, using the
  `!text` nearest-value logic of §8.2).
- **Random:** `random()` ~ U(0,1), `randomgauss()` ~ N(0,1), `randompoisson(x)`. **The generator,
  seeding, and stream are `[UNSPECIFIED]` (U1)**, so a translation cannot reproduce a z-Tree random
  stream bit-for-bit. See `02` §5.
- **Time:** `gettime()` returns seconds. The manual gives two origins: "since z-Tree has been started",
  with ~10 ms precision [ZT §3.14.1], and "since the computer was started" [ZT §9.1.11] (U7). Use it only as
  a difference (`RT = gettime() - StartTime`).
- **Strings (≥ 3.4):** `char code mid pos len upper lower trim format stringtonumber(s[,default])
  stringinsert stringdelete replaceall` and the `countstring*` family. `mid`/`pos` are **1-based**. `pos`
  returns 0 when nothing is found. `stringtonumber` returns 0, or the given default, on failure.
- **Color (≥ 4.0):** `rgb rgb255 hsl hsl255`, named colors, `get*` accessors, `mix`/`mixlinear`,
  `getint`, `colorcomplexity`. These matter for display and rarely for model dynamics.
- **Table functions** [ZT §9.1.14]: `count() count(c)`, `sum average minimum maximum median product
  stddev` taking `(x)` or `(c, x)`, `find(x) find(c, x)`, and `regressionslope(x,y) (c,x,y)`.
  - `find` returns the value from the **first record from the top** that satisfies `c` [ZT §3.2.1].
    What `find` returns when **no** record matches is `[UNSPECIFIED]` (U4).
  - The formal grammar also lists `pearsoncorr` and `spearmancorr` without further documentation
    [ZT §9.1.16] `[UNSPECIFIED]` (U8).
  - Whether `stddev` is the population or the sample statistic is `[UNSPECIFIED]` (U4).
  - The behaviour of `average`/`median`/`minimum` over an empty selection is `[UNSPECIFIED]` (U4).
- `same(x)` abbreviates `x == :x` and is meaningful only inside table functions [ZT §3.2.6, §9.1.11].
- **No exception handling.** Illegal arguments (division by zero, `ln` of a negative) "produce
  unpredictable results and may cause z-Tree to crash" [ZT §9.1.1]. A translation should **guard and
  report** such cases instead of reproducing undefined behaviour.

## 6. Evaluation model, the core semantics

### 6.1 Record-by-record execution [ZT §3.1.1, §3.2.2]

A program is attached to one table. It runs **once per record, executing all of its statements for
record 1, then all of them for record 2, and so on.** It does *not* run each statement over the whole
column before moving on:

```
for r in records(T):           # z-Tree semantics
    for stmt in program:        # NOT: for stmt: for r
        exec(stmt, current=r)
```

This means a table function inside the same program sees **partially updated columns**. The manual's
flawed example (`Value = Endowment * ValuePerUnit; TotalValue = sum(Value);`) gives record 1 a wrong
`TotalValue` (6 + undefined) and record 2 the right one (26) [ZT §3.2.2]. The manual's rule is that every
variable used inside a table function must be computed in a program *above* the one that contains the
table function. Splitting a computation across programs yields column-by-column order [ZT §3.2.2,
§3.2.10, §3.3.8].

**This is the single most important thing to preserve.** A translator must *not* "fix" a buggy
same-program table function by vectorizing it, unless the goal is explicitly a corrected model and not
a replication. See `02` §4.1.

### 6.2 Program ordering within a stage [ZT §9.3]

- **Start = Wait for all.** Program 1 runs over all records, then program 2 over all records, and so on.
- **Any other Start option.** Programs run **per entering subject**: all programs for the first subject
  to enter, then all for the next. `globals` programs run only for the **first** entering subject,
  `summary` programs only for the **last**, `subjects`/`session` programs for that subject's own record,
  and user tables according to their *program execution* option. When a contracts/user-table program has
  an **owner variable**, it runs only on records whose owner variable equals the subject's `Subject`.
- `Participate` is reset to 1 before the stage's programs. It is read **only after all programs have
  run**. It controls which screens are shown and **does not stop program execution** [ZT §3.5.1, §9.3].

### 6.3 Period start order [ZT §3.3.3, §7.3, §9.3]

1. Standard variables are set (`Period`, `Subject`, `Group` from the parameter table). `Profit` is
   reset to 0 [ZT §3.1.6].
2. Background programs run.
3. The specific-parameter program runs (`subjects`, current period's cell).
4. The role-parameter program runs (`subjects`).
5. The period-parameter program runs (`globals`).
6. The first stage's programs run.

### 6.4 Scope environments [ZT §3.2.3–3.2.4, §9.2]

The **scope chain** decides which record an unqualified or `:`-qualified variable resolves to.
`t.fn(…)` evaluates a table function over table `t`, and `t.do{}` iterates `t`. Each of them pushes the
iterated record onto the chain. Inside, a bare `V` means the iterated record, `:V` means one level out,
`::V` means two levels out, and `\V` means `globals`. The manual's worked table [ZT §3.2.4], with `A =
(2,4,8)` and `B = (5,12,7)`:

| Program | record 1 | record 2 | record 3 |
|---|---|---|---|
| `C = sum(A*B)` | 114 | 114 | 114 |
| `D = sum(:A*B)` | 48 | 96 | 192 |
| `E = sum(:A*:B)` | 30 | 144 | 168 |

**Autoscope** (on by default): when a name is not a variable of the current table, z-Tree searches the
scope chain outward [ZT §7.2]. This is what makes unqualified cross-table references work, and it is
also why a later-added column with the same name silently rebinds them [ZT §3.2.4]. **Translators
resolve every name statically to an explicit (table, scope-depth) pair at translation time and record
the resolution.**

Base scope environments:

| Program context | Chain (innermost first) | Records executed |
|---|---|---|
| stage/background program in `globals` | `globals` | the one record, if its condition holds |
| … in `summary` | `summary : globals` | current period's record |
| … in `subjects` | `subjects : globals` | all subjects (or the entering subject, §6.2) |
| … in `session` | `session : subjects : globals` | all records |
| … in another table, no owner var | `T : globals` | all records (satisfying the condition) |
| … in another table, owner var `O` | `T : subjects : globals` | as `subjects.do{ T.do{ if (O == :Subject) … } }` |
| **button / plot input / on-off trigger** | `target : subject-who-acted : globals` | a program in the **target table `T` without a condition** runs on the **selected or created record only**. With a condition it runs over all records of `T` satisfying it, with chain `T : subject : globals`. A program in any other table `X` runs over all records of `X`, with chain `X : subject : globals`, and **cannot reach the selected record directly**. To use it from `X`, write the program in `T` and call `X.do{…}` inside it [ZT §9.2.2]. Owner variables are not allowed here. |

Special cases [ZT §9.2.3–9.2.4]:

- In a **contract creation box**, two separate facts apply:
  - the new record is not yet in the table, so conditioned programs in the contracts table cover only
    the old records [ZT §9.2.3];
  - programs and checker conditions run **only in the new record**, not over the contracts table, so a
    table function over the table needs an explicit prefix. The improvement rule is therefore written
    `Price > contracts.maximum(Seller == -1, Price)` [ZT §3.6.8].
- **Multi-record** creation or grid edits run the programs for each (target record × `X` record)
  combination, target-major.

## 7. Stage flow: the state machine [ZT §3.1.3, §3.5, §3.6.9, §3.7, §8.3.2]

Each subject is in `active(stage)` or `waiting(stage)` for some stage, or is `Ready` between treatments.
The clients' table shows these states as `*** name ***` and `- name -` [ZT §8.5.1].

```
period p:  for stage s in order:
  ENTRY  gated by Start option:
         Wait for all   (default) — all subjects are ≥ waiting(s-1)
         Start if possible        — immediately after finishing s-1
         Start if <cond>          — cond, evaluated in the subjects table (may never become true → hang)
         + "At most one per group in stage" [+ "... and in previous stage(s)"] → a serial queue:
           one subject per group at a time, ordered by lowest Priority, otherwise random [ZT §3.7]
  PROGRAMS (§6.2)   then   if Participate == 0 → go straight to waiting(s), no screen change
  ACTIVE   until: a button concludes the stage (non-auction stage) | LeaveStage = 1 | timeout rule
  WAITING  until the next stage's Start condition holds
period ends when all subjects are in waiting(last stage)
treatment ends after NumPeriods, or repeats if globals.RepeatTreatment > 0 [ZT §3.12.4]
```

- **Timeout** is an expression evaluated in `globals`, in seconds. A negative value means unlimited, and
  0 means the stage ends immediately. *Leave stage after timeout*: **If no input** (default: leave on
  timeout only when the stage requires no input; otherwise show "Please make your decision now" and
  wait), **Yes** (leave even without input; the manual advises the experimenter to set sensible defaults
  for input variables, which z-Tree does not do automatically), **No** [ZT §3.5.3, §8.3.2].
- **Buttons** conclude the stage only after all input checks and checkers pass (§8.1). **By default**
  they do not conclude an auction stage. Each button's *Leave Stage* option can override this default
  [ZT §3.6.1, §8.3.24].
- **Auction stage** (a stage with an automatic timeout). It forms one auction together with "all the
  following auction stages whose start option is 'start if possible'". That these must be consecutive
  is this document's reading, not the manual's words. The auction starts and ends
  **simultaneously for all subjects**, and **all programs of all its stages run before it starts**. It
  ends at timeout unless `globals.AuctionNoStop = 1`. It ends immediately when `globals.AuctionStop = 1`
  [ZT §3.6.9].
- **No backward movement** between stages. Paging back and forth is emulated with display conditions
  inside one stage [ZT §3.12.3].
- **Indefinite horizons:** in a one-period treatment, set `globals.RepeatTreatment > 0` to repeat it.
  The period counter continues, which z-Tree implements by rewriting the period and trial counts
  [ZT §3.12.4].

## 8. Interaction elements that carry semantics

A translation keeps the **semantics** of UI elements (the constraints they impose and the state they
write) and drops their **presentation**.

### 8.1 Input validation [ZT §3.1.5, §8.3.25–8.3.26]

- An input item requires a value unless *Empty allowed* is set. If a *Default* is given, an empty field
  takes that value.
- A numeric input must satisfy `Minimum ≤ x ≤ Maximum` and must be **a multiple of the Layout
  resolution**. These three checks are the admissible action set a translated agent policy must respect.
- After the item checks, a button runs its **checkers**. A checker is a condition plus a message shown
  when the condition fails. The dialog has a "yes"-button field (accept anyway) and a "no"-button
  field (reject), and which fields are filled decides the checker's force:
  - *no*-only: the condition is mandatory and the input is rejected.
  - *yes*-only: a warning, and the input is accepted.
  - *yes* + *no*: the message asks a question, and the subject chooses.
- The **button's programs run only after every check passes** [ZT §8.3.24].

### 8.2 Layout options that encode values [ZT §3.4.1, §8.3.26]

- `!text: v1="a"; v2="b";` displays the label **nearest** to the value. As input it accepts exactly
  those labels.
- `!radio`, `!radiosequence`, `!radioline`, `!slider`, `!scrollbar`, `!checkbox` (0/1), and `!string`
  (min/max = character count) define **finite or discretized choice sets**.
- `!button: v1="accept"; v0="reject";` is an input that **also acts as the stage-concluding button**,
  and at most one variable per screen may use it.

### 8.3 Markets: the contracts-table idiom [ZT §3.6]

- A **contract creation box** creates `Num. records` new records from its input items. Its button's
  program then fills the remaining fields from the scope, e.g. `Seller = :Subject; Buyer = -1;
  Creator = :Subject;` [ZT §3.6.4, §8.3.16].
- A **contract list box** shows records filtered by *Condition* and ordered by *Sorting*
  (`a; -b` = ascending `a`, then descending `b`). Its button **selects one record** and runs the
  program on it [ZT §3.6.5, §8.3.17]. Since 3.2.4, z-Tree automatically checks that the selected offer
  is still available [ZT §3.6.8].
- A **contract grid box** edits several contract records at once [ZT §3.6.11, §8.3.18].
- The canonical double-auction encoding is the `Seller/Buyer/Creator/Price` state table, where
  `-1` = open and `-2` = withdrawn [ZT §3.6.2]:

| State | Seller | Buyer | Creator |
|---|---|---|---|
| open ask | seller id | −1 | seller id |
| open bid | −1 | buyer id | buyer id |
| traded | seller id | buyer id | maker id |
| withdrawn ask | seller id | −2 | seller id |
| withdrawn bid | −2 | buyer id | buyer id |

- On acceptance, the accept-button program cancels **all other open offers of both counterparties**
  (`contracts.do{…}` setting `-2`) and settles the trade with `subjects.do{…}` [ZT §3.6.7]. Nothing is
  deleted. The table is an **append-only event log** that holds the entire order history.
- **Posted-offer markets** combine a normal contract creation stage with a serial buyer stage using
  "At most one per group", `Priority`, and "Start if possible" [ZT §3.7].
- **Clock / Dutch / ascending auctions** use `later(…) repeat { Price = Price - step; }` plus
  `LeaveStage` for the whole group [ZT §3.8].

### 8.4 Other active elements

- **Display condition** on a box. It is evaluated in `subjects` and re-evaluated on every data change
  **on the client** [ZT §3.12.2, §8.3.8].
- **Chat box.** Pressing Enter appends a record whose text is stored quoted and cannot be modified
  [ZT §3.9.1, §8.3.22].
- **Plot input** actions `new`/`select`/`drag`. Each carries a program that runs on release
  [ZT §3.11.4, §8.3.31].
- **On-off trigger.** Runs a program when its box is shown or hidden [ZT §8.3.23].
- **Event time** variables, filled on the client in seconds since the period start [ZT §3.14.2], at a
  10–16 ms timer resolution [ZT §8.3.23–8.3.24, §8.3.26].
- **Message box.** Redirects z-Tree messages into the screen [ZT §8.3.19].

### 8.5 Payoff bookkeeping [ZT §3.1.6, §5.11, §7.2]

- `Profit` is reset to 0 at the start of each period. `TotalProfit` = Σ `Profit` over the treatment,
  including the current period, plus the lump sum.
- At treatment end, `TotalProfit` × exchange rate accrues to `session.FinalProfit`.
- **Bankruptcy rules** decide what happens when losses exceed prior profit, lump sum, and show-up fee:
  invest the show-up fee and continue, drop out (state OUT), or notify the experimenter. Money may be
  injected (`MoneyAdded`).

## 9. Matching [ZT §3.2.7, §3.3.4, §3.3.10, §8.3.49]

`Group` is an ordinary `subjects` variable. It is initialized each period from the parameter table and
may be overwritten by programs.

- **Menu matchings** write group numbers into the parameter table: *Partner* (fixed blocks), *As first
  selected period*, *Stranger* (random each period), *Perfect stranger* (no pair meets twice, feasible
  for a limited number of periods, after which group 1 is assigned), *Typed perfect stranger* (role-
  respecting), and *Transform* (add/multiply/shuffle IDs, which builds independent **matching groups**).
  These commands do not define a logical matching structure. They must be re-applied whenever the
  subject or period counts change [ZT §3.3.4].
- **Programmatic matching** (the manual's reference code, in a `globals` program) [ZT §3.3.10]:

```
// Partner 111222333…
subjects.do { Group = roundup(Subject / NumInGroup, 1); }
// Partner 123123…
subjects.do { Group = 1 + mod(Subject - 1, NumInGroup); }
// Stranger (re-draw on ties)
repeat {
  subjects.do { R = random(); }
  subjects.do { Rank = count(R >= :R); }
} while (subjects.sum(Rank) - N * (N + 1) / 2 > .5);
subjects.do { Group = 1 + rounddown((Rank - .5) / NumInGroup, 1); }
```

Restricting a table function to one's own group uses `sum(same(Group), x)`. Finding the partner in a
pair uses `find(same(Group) & not(same(Subject)), x)` [ZT §3.2.6, §3.3.7].

## 10. Time, deferred actions, and client-side timing [ZT §3.8, §3.14]

- `later` runs on the **server**, in the scope where it was called. Its ticks can drift under load. For
  a displayed clock, the manual pairs it with `gettime()` and a catch-up loop [ZT §3.8.6].
- The stage timer "counts from when the time gets control", which adds some delay [ZT §3.8.6].
- Precise response times come only from **client** event times and not from server `gettime()`
  [ZT §3.14]. z-Leaf `/logtime` writes an unsynchronized per-client time file [ZT §11.3].

## 11. External interfaces: the authority-bearing features

These features give a treatment **ambient authority** beyond its own tables. `02-translation-guide.md`
§6 maps each one to an explicit baseAgent capability.

| Feature | Authority it exercises | Pin |
|---|---|---|
| **External Program** | Starts an arbitrary Windows command line on the **z-Tree PC or on selected z-Leaf PCs**, in a given directory. "There is no error message if the program cannot be started." | [ZT §8.3.7] |
| **Table Loader** | Reads a tab-separated table file and **appends to or replaces** tables. Replace is "potentially dangerous". | [ZT §8.3.4] |
| **Table Dumper** | Writes named tables to a file path. | [ZT §8.3.5] |
| **Connector / Inlet / Outlet** | Opens a socket connection from z-Leaf to a host and port, active or passive, with auto-reconnect. Wire format: text lines `z-Leaf Connector⇥<msgID>⇥v1⇥v2…`. Inlets **create records and trigger programs**, and outlets send a table's records (all of them on connect, then each new one). | [ZT §3.15.2, §8.3.27–8.3.29] |
| **Multimedia box / plot rect picture** | Reads a media file path on the client. | [ZT §8.3.20, §8.3.35] |
| **Command-line directories** | `/datadir /xlsdir /privdir /gsfdir /tempdir /leafdir /dir …` place data, and `/treatment` auto-starts a treatment. | [ZT §6.6, §11.2] |
| **Network** | Server listens on TCP `7000 + channel`. z-Leaf listens on ≤ 7999 for restarts. Clients find the server through `server.eec` or `/server`. | [ZT §5.5] |

The Zurich lab's own least-privilege practice is to give subjects **read-only** access to the z-Leaf
directory and keep experimenter data elsewhere [ZT §6.1, §6.6]. This is a filesystem-level precedent
for the attenuation baseAgent makes explicit.

## 12. Operating z-Tree (the "working with" checklist)

- **Local test bed:** start one `ztree.exe` and several `zleaf.exe /name A`, `/name B`, … (a `.bat`
  with `start zleaf.exe /name first /language english` lines). Open *Run → Clients' Table*, then *Run
  → Start Treatment* [ZT §2.5–2.7, §6.3]. Test with fewer subjects and one period first. Skip stages
  with *Run → Leave Stage* and *Stop after this period* (testing only) [ZT §2.6, §8.5.11–8.5.12].
- **Several z-Trees on one PC:** use `/channel ch` [ZT §5.5.2, §6.5].
- **Language:** `/language en`. The default is German, and z-Leaf error messages follow the z-Leaf
  option [ZT §2.7, §11.1].
- **Session flow:** prepare → start z-Tree → start clients → *Save Client Order* → start treatments →
  questionnaire with address form (which writes the `.pay` file) → pay → *Tools* for analysis
  [ZT §5.1–5.8, §4].
- **Crash recovery:**
  - A client can simply restart, or be replaced by *Discard a client* and dragging the new client into
    its slot [ZT §5.9, §8.5.10].
  - For a server crash: restart z-Tree → *Restart all clients* → *Restore Client Order* → *Reload
    Database* → set practice periods to −n → restart the treatment [ZT §5.10].
- **Questionnaires:** answers are stored as text only and cannot be used in programs. `Participate`
  for question forms lives in the `session` table [ZT §4.1–4.2].

## 13. Manual gaps and inconsistencies (the `[UNSPECIFIED]` register)

| # | Item | Status | Translator action |
|---|---|---|---|
| U1 | RNG algorithm, seeding, stream per call | not documented | never claim bit-identical random draws; see `02` §5 |
| U2 | `&`/`|` relative precedence, short-circuit | grammar suggests equal and right-grouping | emit explicit parentheses and flag |
| U3 | `mod(x,y)` sign for negative operands | not documented | flag any negative operand; verify |
| U4 | `find` with no match; `average`/`median`/`min`/`max` over an empty set; `stddev` sample vs population | not documented | flag; choose an explicit convention and record it |
| U5 | Array index tie-rounding | not documented | flag half-way indices |
| U6 | Exported `.ztt` text grammar | "not described in detail" | parse by inspection; confirm against the GUI |
| U7 | `gettime()` origin | two statements disagree (§3.14.1 vs §9.1.11) | use differences only |
| U8 | `pearsoncorr`, `spearmancorr` | in the grammar only | verify before relying on them |
| U9 | `logfile` table schema | not documented | — |
| U10 | Value of an unassigned cell | "undefined … often zero" / "set to zero in current implementation" | initialize to 0 and flag reliance |
| U11 | `iterator` removal version | §3.10.2 vs §9.1.15 wording | irrelevant for 4.x treatments |
| U12 | z-Tree's internal float algorithm for `round`/layout and intermediate precision | not documented; the tie rule is inferred from examples | a binary64 port matches only up to this; flag decimal-tie sites and compare against a session file |

## References

Fischbacher, Urs. 2007. "z-Tree: Zurich Toolbox for Ready-made Economic Experiments." *Experimental Economics* 10 (2): 171–178. https://doi.org/10.1007/s10683-006-9159-4.

Fischbacher, Urs, Katharine Bendrick, and Stefan Schmid. 2019. *z-Tree 4.1 Tutorial and Reference Manual*. University of Zurich, Department of Economics; Thurgau Institute of Economics at the University of Konstanz. https://www.ztree.uzh.ch/static/doc/manual_v4.pdf.
