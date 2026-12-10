#!/usr/bin/env python3
"""models/ask_entry.py — the python-askline entry (P0-PY-ASK). It runs the Python reference models over the
native stdio ASK protocol.

It is the Python counterpart of the ports' ``--augmented`` entries (ports/c/*.c ``*_augmented``,
ports/endojs/augmented.mjs). In augmented mode stdout carries ONLY ``ASK ...`` lines (augment/ask_line.py,
which mirrors ports/c/core/ba_augmented.h) and one final ``END k=v ...`` line with the ports' metric keys:

  schelling   END seg0=%.6f segF=%.6f
  sugarscape  END population=%d gini=%.6f
  zi          END ce_price=%.6f mean_price=%.6f efficiency=%.6f trades=%d

zi END follows C++ (ports/cpp/src/zi_traders.cpp:367): keys as in C++/Rust/Julia/Endo.js, with ``trades`` an
integer TOTAL, as in C and C++ and as ``run_inloop.py`` reports it. Rust, Julia and Endo.js print the
per-period MEAN under the same key; that cross-port value difference predates this entry. A zero-trade mean
price prints 0, as every port does.

Usage:
  python3 models/ask_entry.py --seam schelling|sugarscape|zi [--seed 42] [--steps T]
                              [--config inloop|ports] [--augmented] [--no-ask | --plain]
                              [--n N --width W --height H --vision-min a --vision-max b]

Modes:
  --augmented  arm the stdio seam: one ASK per decision, and the host's reply replaces the rule pick.
  --no-ask     disarm the seam INSIDE THE SAME ENTRY (same agent classes, rule drawn, no I/O). This is the
               ports' ``--no-ask`` (P0-CERT): END under an all-fallback host == END under --no-ask (PARITY), by
               construction. It overrides --augmented, which the host driver always appends.
  --plain      run the PLAIN agent classes (llm_agents=False). This is exactly run_inloop.py's deterministic
               baseline. It differs from --no-ask ONLY on schelling: the Python plain SchellingAgent moves to
               ANY empty cell within move_radius 6, while the augmented agent's rule (LLMSchellingAgent and
               all five native ports) draws from the FIRST 8 empties. See the certification test.

Configs (--config). Defaults reproduce run_inloop.py's ``sim_*`` functions (:273-303), so python-askline and
python-native run the same model and certification is at identical args:
  inloop  schelling 30x30, density 0.80, threshold 0.55, 40 ticks
          sugarscape n=80, 20x20, vision 1..1, 25 ticks
          zi 4 periods
  ports   sugarscape n=400, 50x50, vision 1..6, metabolism 1..4, sugar 5..25, growback 1, 40 ticks. This is the
          operator's D7 pin (ports/c/sugarscape.c:333-334). It is the canonical CROSS-LANGUAGE config and the
          one the registry (experiments/battery/python_askline_registry.mjs) uses. schelling and zi are the
          same in both configs. Explicit --steps/--n/--width/--height/--vision-* override either config.

D14 (operator, 2026-10-02): every decision draws the rule's pick FIRST, using the same RNG call the legacy
lazy default would make, and the ctx/desc forms emit ``rule <k>``. So under an all-fallback host the RNG
stream equals run_inloop.py's LLM leg. When the host answers validly it diverges from run_inloop.py, which
draws only on fallback. dga is NOT supported: it is BLOCKED on P0-PY-DGA-SEAM (and DEFERRED by the operator).

POLA: the augmented agents hold a ``model`` capability minted from a sentinel backend that refuses every call.
The ONLY decision channel is the AskLine transport, and the host owns prompting, the provider and the budget.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from augment.ask_line import AskLine  # noqa: E402

SEAMS = ("schelling", "sugarscape", "zi")

# Per-config model kwargs + default steps. "inloop" == experiments/battery/run_inloop.py sim_* (line refs above).
CONFIGS = {
    "inloop": {
        "schelling": (dict(width=30, height=30, density=0.80, threshold=0.55), 40),
        "sugarscape": (dict(n=80, width=20, height=20, vision_min=1, vision_max=1), 25),
        "zi": (dict(), 4),
    },
    "ports": {
        "schelling": (dict(width=30, height=30, density=0.80, threshold=0.55), 40),
        "sugarscape": (dict(n=400, width=50, height=50, vision_min=1, vision_max=6), 40),
        "zi": (dict(), 4),
    },
}


class _RefusingBackend:
    """Sentinel ModelBackend: the askline agents never call their `model` cap. If anything did, it fails
    closed (manager -> backend-unavailable -> rule) and never reaches a provider."""

    def answer(self, prompt, **_kw):
        raise RuntimeError("python-askline: decisions go through the stdio ASK seam, not the model cap")


# ---- askline agent subclasses (the call sites; legacy legality + RNG calls, D14 draw-first) ---------------
def _agent_classes(ask: AskLine):
    from models.schelling import LLMSchellingAgent, _STAY
    from models.sugarscape_agents import LLMSugarAgent, rule_m_choice, rule_m_optimal
    from models.zi_traders import LLMTrader

    class AskSchellingAgent(LLMSchellingAgent):
        """models/schelling.py:219-250 with the stdio transport in place of request_choice."""
        __slots__ = ()

        def _choose_move(self):
            census = self.cap("census")
            rng = self.cap("rng")
            cands = census.candidate_social_counts()
            if len(cands) > 8:
                cands = cands[:8]
            move_cells = [c for (c, _s, _o) in cands]
            cur_same, cur_other = census.same_other_counts()
            cur_total = cur_same + cur_other
            fracs = [cur_same / cur_total if cur_total else 1.0]
            for (_cell, same, other) in cands:
                total = same + other
                fracs.append(same / total if total else 1.0)
            options = [_STAY] + move_cells
            # D14: draw FIRST. random.choice(seq) == seq[_randbelow(len(seq))], so choosing over the option
            # indices 1..n consumes the RNG exactly as the legacy default `rng.choice(move_cells)`.
            rule_idx = rng.choice(range(1, len(move_cells) + 1))
            idx, from_host = ask.pick_ctx(len(options), rule_idx, fracs, agent=self.aid)
            self.decided_by = "llm" if from_host else "default"
            self.decide_reason = "ok" if from_host else "rule"
            return options[idx]

    class AskSugarAgent(LLMSugarAgent):
        """models/sugarscape_agents.py:318-340 with the stdio transport in place of request_choice."""
        __slots__ = ()

        def _choose(self, candidates):
            rng = self.cap("rng")
            # D14: draw FIRST (the legacy `_default`'s rule_m_choice: RNG only on ties), then map it to the
            # FIRST candidate with that cell, as `_default`'s `next(...)` does.
            cell = rule_m_choice(candidates, rng)
            rule_idx = next(i for i, c in enumerate(candidates) if c[0] == cell)
            feats = []
            for (_cell, sugar, dist) in candidates:
                feats.extend((sugar, dist))
            idx, from_host = ask.pick_desc(len(candidates), rule_idx, "sugdesc", feats, 2, agent=self.aid)
            chosen = candidates[idx][0]
            self.decided_by = "llm" if from_host else "default"
            self.decide_reason = "ok" if from_host else "rule"
            self.agreed = (chosen in rule_m_optimal(candidates)) if from_host else None
            return chosen

    class AskTrader(LLMTrader):
        """models/zi_traders.py:269-283 with the stdio transport in place of request_value."""
        __slots__ = ()

        def _choose_price(self, lo, hi, market):
            rng = self.cap("rng")
            rule_value = rng.randint(lo, hi)          # D14: draw FIRST (the legacy default's draw)
            price, from_host = ask.pick_zi(self.role, lo, hi, market.best_bid(), market.best_ask(),
                                           market.ceiling(), rule_value, agent=self.aid)
            self.decided_by = "llm" if from_host else "default"
            self.decide_reason = "ok" if from_host else "rule"
            return price

    return AskSchellingAgent, AskSugarAgent, AskTrader


# ---- END lines (shared with the certification reference so formatting cannot drift) -----------------------
def end_schelling(m) -> str:
    seg = m.data("segregation")
    return f"END seg0={seg[0]:.6f} segF={seg[-1]:.6f}"


def end_sugarscape(m) -> str:
    from models.sugarscape import gini
    return f"END population={len(m.agents)} gini={gini([a.sugar for a in m.agents]):.6f}"


def end_zi(m, period_prices, period_surplus) -> str:
    all_prices = [p for per in period_prices for p in per]
    mean_price = (sum(all_prices) / len(all_prices)) if all_prices else 0.0
    periods = len(period_prices)
    max_possible = m.max_surplus * periods
    eff = (sum(period_surplus) / max_possible) if max_possible else 0.0
    return (f"END ce_price={m.ce_price:.6f} mean_price={mean_price:.6f} "
            f"efficiency={eff:.6f} trades={len(all_prices)}")


def run_zi_periods(m, periods: int):
    """Run `periods` trading periods. Returns (period_prices, period_surplus) as run_simulation computes them."""
    period_prices, period_surplus = [], []
    for _ in range(periods):
        period_prices.append(m.run_period())
        period_surplus.append(sum(a.surplus for a in m.agents))
    return period_prices, period_surplus


# ---- the run -------------------------------------------------------------------------------------------
def run(seam: str, seed: int, steps: int, kwargs: dict, *, mode: str, ask: AskLine) -> str:
    """mode: 'askline' (augmented agents through `ask`, armed or not) | 'plain' (llm_agents=False)."""
    AskSchellingAgent, AskSugarAgent, AskTrader = _agent_classes(ask)
    llm = {} if mode == "plain" else dict(llm_agents=True, backend=_RefusingBackend(), llm_budget=None)
    if seam == "schelling":
        from models.schelling import SchellingModel
        if mode != "plain":
            llm["llm_agent_cls"] = AskSchellingAgent
        m = SchellingModel(seed=seed, **kwargs, **llm).run(steps)
        return end_schelling(m)
    if seam == "sugarscape":
        from models.sugarscape import SugarscapeModel
        if mode != "plain":
            llm["llm_agent_cls"] = AskSugarAgent
        m = SugarscapeModel(seed=seed, **kwargs, **llm).run(steps)
        return end_sugarscape(m)
    if seam == "zi":
        from models.zi_traders import ZIMarketModel
        if mode != "plain":
            llm["llm_agent_cls"] = AskTrader
        m = ZIMarketModel(seed=seed, **kwargs, **llm)
        return end_zi(m, *run_zi_periods(m, steps))
    raise ValueError(f"unsupported seam {seam!r}")


def parse_entry_args(argv=None):
    """The entry's CLI, shared by main() and the in-guest component (wasm/inguest/python/guest_model.py).
    Returns (a, seam, steps, kwargs), or raises SystemExit (argparse) / returns None after a stderr message."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--seam", required=True,
                   help="schelling | sugarscape | zi (dga is BLOCKED on P0-PY-DGA-SEAM)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--steps", type=int, default=None, help="ticks (zi: trading periods)")
    p.add_argument("--config", choices=sorted(CONFIGS), default="inloop")
    p.add_argument("--augmented", action="store_true")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--no-ask", dest="no_ask", action="store_true")
    g.add_argument("--plain", action="store_true")
    for k in ("n", "width", "height", "vision-min", "vision-max"):
        p.add_argument(f"--{k}", type=int, default=None)
    a = p.parse_args(argv)
    if a.seam == "dga":
        print("ask_entry: dga is BLOCKED on P0-PY-DGA-SEAM (and deferred by the operator)", file=sys.stderr)
        return None
    if a.seam not in SEAMS:
        print(f"ask_entry: unknown seam {a.seam!r}", file=sys.stderr)
        return None
    kwargs, default_steps = CONFIGS[a.config][a.seam]
    kwargs = dict(kwargs)
    for k in ("n", "width", "height", "vision_min", "vision_max"):
        v = getattr(a, k)
        if v is not None:
            if a.seam != "sugarscape" and k in ("n", "vision_min", "vision_max"):
                p.error(f"--{k.replace('_', '-')} applies to sugarscape only")
            if a.seam == "zi":
                p.error("zi takes no geometry overrides")
            kwargs[k] = v
    steps = a.steps if a.steps is not None else default_steps
    return a, a.seam, steps, kwargs


def main(argv=None) -> int:
    parsed = parse_entry_args(argv)
    if parsed is None:
        return 2
    a, _seam, steps, kwargs = parsed
    ask = AskLine(armed=(a.augmented and not a.no_ask and not a.plain))
    end = run(a.seam, a.seed, steps, kwargs, mode=("plain" if a.plain else "askline"), ask=ask)
    sys.stdout.write(end + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
