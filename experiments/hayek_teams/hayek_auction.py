"""Baum's Hayek Machine auctioneer with strict money conservation and POLA transfer.

Implements the economic credit-assignment mechanism of Baum (1999):
  * Teams hold explicit `wealth` balances (initialized to `initial_wealth`).
  * Each step, teams submit `(bid, action)` proposals with `0 <= bid <= wealth`.
  * The highest valid bidder wins temporary, revocable ownership of the world capability,
    pays `bid` to the previously active owner (or to `world_bank` on step 0), executes
    its action, and receives any external world reward (terminal and/or intermediate).
  * Money conservation invariant: at every step,
        sum(team_wealth.values()) + world_bank == initial_total_money + cumulative_external_rewards
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Optional


@dataclass(frozen=True)
class AuctionProposal:
    """A team's bid and proposed action for one Hayek Machine auction step."""

    team_slug: str
    bid: float
    action: dict[str, Any]
    valid: bool = True


@dataclass(frozen=True)
class AuctionStepRecord:
    """Immutable audit record of one Hayek auction round."""

    step: int
    winner: Optional[str]
    prev_owner: Optional[str]
    winning_bid: float
    world_reward: float
    wealth_after: dict[str, float]
    world_bank_after: float


class HayekAuctioneer:
    """Property-rights auctioneer enforcing strict money conservation."""

    def __init__(
        self,
        team_slugs: Iterable[str],
        *,
        initial_wealth: float = 100.0,
        intermediate_reward: bool = True,
        terminal_reward: float = 100.0,
        step_progress_reward: float = 10.0,
    ) -> None:
        slugs = list(team_slugs)
        if not slugs:
            raise ValueError("HayekAuctioneer requires at least one team")
        if initial_wealth < 0:
            raise ValueError("initial_wealth must be >= 0")
        self.wealth: dict[str, float] = {s: float(initial_wealth) for s in slugs}
        self.initial_total_money: float = float(initial_wealth) * len(slugs)
        self.world_bank: float = 0.0
        self.cumulative_external_rewards: float = 0.0
        self.prev_owner: Optional[str] = None
        self.intermediate_reward = bool(intermediate_reward)
        self.terminal_reward = float(terminal_reward)
        self.step_progress_reward = float(step_progress_reward)
        self.ledger: list[AuctionStepRecord] = []

    def select_winner(
        self,
        proposals: list[AuctionProposal],
        *,
        step: Optional[int] = None,
    ) -> Optional[AuctionProposal]:
        """Select the highest valid, affordable bid.

        Tie-breaking avoids alphabetical lock-in (e.g. 'excavation' always beating
        'placement'): on an exact bid tie, prefer a challenger (`team_slug != prev_owner`)
        and otherwise rotate deterministically by step index.
        """
        eligible: list[AuctionProposal] = []
        for p in proposals:
            if not p.valid:
                continue
            if p.team_slug not in self.wealth:
                continue
            if p.bid < 0 or p.bid > self.wealth[p.team_slug] + 1e-9:
                continue
            eligible.append(p)
        if not eligible:
            return None
        slugs = list(self.wealth.keys())
        rot = (len(self.ledger) if step is None else int(step)) % len(slugs)
        order = {s: (i - rot) % len(slugs) for i, s in enumerate(slugs)}
        eligible.sort(
            key=lambda p: (
                -p.bid,
                1 if (self.prev_owner is not None and p.team_slug == self.prev_owner) else 0,
                order.get(p.team_slug, 0),
            )
        )
        return eligible[0]

    def settle_step(
        self,
        step: int,
        winner: Optional[AuctionProposal],
        *,
        solved: bool = False,
        progress_delta: int = 0,
    ) -> AuctionStepRecord:
        """Transfer winning bid to previous owner (or world_bank on step 0 / self-retention) and pay rewards."""
        prev = self.prev_owner
        winning_bid = 0.0
        reward = 0.0

        if winner is not None:
            winning_bid = min(float(winner.bid), self.wealth[winner.team_slug])
            self.wealth[winner.team_slug] -= winning_bid
            if prev is not None:
                # Pure Baum (1999) conservation: winning bid transfers to previous owner
                # (when prev == winner, money stays inside the economy rather than burning to world_bank,
                # preventing bankruptcy during multi-step excavation runs).
                self.wealth[prev] += winning_bid
            else:
                self.world_bank += winning_bid

            if self.intermediate_reward and progress_delta > 0:
                reward += self.step_progress_reward * progress_delta
            if solved:
                reward += self.terminal_reward

            if reward > 0.0:
                self.wealth[winner.team_slug] += reward
                self.cumulative_external_rewards += reward

            self.prev_owner = winner.team_slug

        rec = AuctionStepRecord(
            step=step,
            winner=winner.team_slug if winner is not None else None,
            prev_owner=prev,
            winning_bid=winning_bid,
            world_reward=reward,
            wealth_after=dict(self.wealth),
            world_bank_after=self.world_bank,
        )
        self.ledger.append(rec)
        return rec

    def check_money_conservation(self, tol: float = 1e-6) -> bool:
        """Verify strict conservation: sum(wealth) + world_bank == initial + external_rewards."""
        total_now = sum(self.wealth.values()) + self.world_bank
        expected = self.initial_total_money + self.cumulative_external_rewards
        return abs(total_now - expected) <= tol
