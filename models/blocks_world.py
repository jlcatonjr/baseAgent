"""Baum's 4-Stack Colored Blocks World (Hayek Machine) on the baseAgent POLA core.

Implements the exact 4-stack block-copying planning domain used in:

    Baum, E. B. (1999). "Toward a Model of Intelligence as an Economy of Agents."
    Machine Learning 35(2): 155-185.

    Baum, E. B., and I. Durdanovic (2000). "An Evolutionary Post Production System."
    (Hayek4).

Domain rules
------------
* 4 stacks indexed 0, 1, 2, 3, with `n_blocks` total blocks across `n_colors` colors.
* Stack 0 is an immutable target template of height `n_blocks` (bottom-to-top).
* Stacks 1, 2, 3 initially hold the exact same multiset of colored blocks as Stack 0,
  distributed deterministically from the model seed (guaranteed not already solved).
* Legal moves: `move(src, dst)` pops the top block of `src` and pushes it onto `dst`
  for `src, dst in {1, 2, 3}`, `src != dst`, `len(stack[src]) > 0`.
* Termination: `assert_done()` ends the episode (`solved = (stack[1] == stack[0])`),
  or the episode terminates unsolved when `moves_used >= max_moves` (default `5 * n_blocks`).

POLA / capability structure
---------------------------
* `BlocksWorldReadView`: read-only snapshot of stacks, matched bottom-up prefix length,
  remaining move budget, and legal moves. Never exposes mutable state or the model.
* `BlocksWorldMoveCap`: attenuated, revocable write capability optionally restricted to a
  subset of `(src, dst)` pairs and `allow_done`, enabling repository-like `TeamDomain`
  partitioning (e.g., Excavation vs. Placement vs. Read-Only Prefix Auditor).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from baseagent import Capability, Model

DEFAULT_COLORS: tuple[str, ...] = ("R", "G", "B", "Y", "O", "P")
MUTABLE_STACKS: frozenset[int] = frozenset((1, 2, 3))
ALL_MOVES: frozenset[tuple[int, int]] = frozenset(
    (s, d) for s in (1, 2, 3) for d in (1, 2, 3) if s != d
)


class RevokeHandle:
    """Authority token held by a parent domain or auctioneer to revoke a granted capability."""

    __slots__ = ("_revoked",)

    def __init__(self) -> None:
        self._revoked = False

    @property
    def revoked(self) -> bool:
        return self._revoked

    def revoke(self) -> None:
        self._revoked = True


@dataclass(frozen=True)
class MoveResult:
    """Immutable record of a Blocks World action outcome."""

    action: str
    src: Optional[int]
    dst: Optional[int]
    prefix_before: int
    prefix_after: int
    moves_used: int
    terminated: bool
    solved: bool


class BlocksWorldReadView(Capability):
    """Read-only POLA view of a BlocksWorldModel (safe for auditors and planners)."""

    __slots__ = ("_model",)

    def __init__(self, model: "BlocksWorldModel") -> None:
        self._model = model

    def target(self) -> tuple[str, ...]:
        return tuple(self._model._stacks[0])

    def stacks(self) -> dict[int, tuple[str, ...]]:
        return {i: tuple(self._model._stacks[i]) for i in range(4)}

    def n_blocks(self) -> int:
        return self._model.n_blocks

    def matched_prefix_len(self) -> int:
        return self._model.matched_prefix_len()

    def moves_used(self) -> int:
        return self._model.moves_used

    def max_moves(self) -> int:
        return self._model.max_moves

    def remaining_moves(self) -> int:
        return max(0, self._model.max_moves - self._model.moves_used)

    def is_terminated(self) -> bool:
        return self._model.terminated

    def is_solved(self) -> bool:
        return self._model.solved

    def legal_moves(self) -> tuple[tuple[int, int], ...]:
        if self._model.terminated:
            return ()
        return tuple(
            (s, d)
            for s in (1, 2, 3)
            if self._model._stacks[s]
            for d in (1, 2, 3)
            if d != s
        )

    def render_text(
        self,
        *,
        allowed_moves: Optional[Iterable[tuple[int, int]]] = None,
        allow_done: bool = True,
    ) -> str:
        """Compact, deterministic text rendering (bottom -> top) for LLM prompts."""
        lines = [
            f"BlocksWorld (n={self._model.n_blocks}, moves={self._model.moves_used}/{self._model.max_moves}, "
            f"matched_prefix={self._model.matched_prefix_len()}/{self._model.n_blocks})",
            f"  Stack 0 (TARGET, read-only): {' '.join(self._model._stacks[0]) or '(empty)'}",
        ]
        for idx in (1, 2, 3):
            label = "GOAL" if idx == 1 else "SCRATCH"
            body = " ".join(self._model._stacks[idx]) or "(empty)"
            lines.append(f"  Stack {idx} ({label}): {body}")
        recent = self._model.history[-3:]
        if recent:
            rec_str = ", ".join(
                f"{r.src}->{r.dst}" if r.action == "move" else "done" for r in recent
            )
            lines.append(f"  Recent moves (last 3): {rec_str}")
        legal = self.legal_moves()
        if allowed_moves is not None:
            allowed_set = frozenset(allowed_moves)
            legal = tuple(m for m in legal if m in allowed_set)
        legal_str = ", ".join(f"{s}->{d}" for s, d in legal) or "(none)"
        done_hint = (
            " | done ALLOWED (Stack 1 == Stack 0)"
            if (allow_done and self._model._stacks[1] == self._model._stacks[0])
            else ""
        )
        lines.append(f"  Your legal moves: {legal_str}{done_hint}")
        return "\n".join(lines)


class BlocksWorldMoveCap(Capability):
    """Attenuated, revocable write capability for Baum's Blocks World."""

    __slots__ = ("_model", "_allowed_moves", "_allow_done", "_revoke_handle", "_owner")

    def __init__(
        self,
        model: "BlocksWorldModel",
        *,
        allowed_moves: Optional[Iterable[tuple[int, int]]] = None,
        allow_done: bool = True,
        revoke_handle: Optional[RevokeHandle] = None,
        owner: str = "agent",
    ) -> None:
        self._model = model
        self._allowed_moves = (
            ALL_MOVES if allowed_moves is None else frozenset(allowed_moves)
        )
        self._allow_done = bool(allow_done)
        self._revoke_handle = revoke_handle if revoke_handle is not None else RevokeHandle()
        self._owner = owner

    @property
    def owner(self) -> str:
        return self._owner

    @property
    def allowed_moves(self) -> frozenset[tuple[int, int]]:
        return self._allowed_moves

    @property
    def allow_done(self) -> bool:
        return self._allow_done

    def _check_active(self) -> None:
        if self._revoke_handle.revoked:
            raise PermissionError(f"BlocksWorldMoveCap for {self._owner!r} has been revoked")

    def move(self, src: int, dst: int) -> MoveResult:
        self._check_active()
        if (src, dst) not in self._allowed_moves:
            raise PermissionError(
                f"capability for {self._owner!r} does not permit move ({src} -> {dst})"
            )
        return self._model._apply_move(src, dst)

    def assert_done(self) -> MoveResult:
        self._check_active()
        if not self._allow_done:
            raise PermissionError(f"capability for {self._owner!r} does not permit assert_done()")
        return self._model._apply_done()


class BlocksWorldModel(Model):
    """Baum's 4-stack colored Blocks World environment as a baseAgent Model."""

    def __init__(
        self,
        n_blocks: int = 6,
        n_colors: int = 4,
        *,
        max_moves: Optional[int] = None,
        seed: int = 0,
    ) -> None:
        if n_blocks < 2:
            raise ValueError("n_blocks must be >= 2")
        if not (2 <= n_colors <= len(DEFAULT_COLORS)):
            raise ValueError(f"n_colors must be in 2..{len(DEFAULT_COLORS)}")
        super().__init__(seed=seed)
        self.n_blocks = n_blocks
        self.n_colors = n_colors
        self.colors = DEFAULT_COLORS[:n_colors]
        self.max_moves = max_moves if max_moves is not None else 5 * n_blocks
        self.moves_used = 0
        self.terminated = False
        self.solved = False
        self.history: list[MoveResult] = []
        self._stacks: list[list[str]] = [[], [], [], []]
        self._init_stacks()

    def _init_stacks(self) -> None:
        rng = self.rng_substream("blocks_world_init")
        target = [rng.choice(self.colors) for _ in range(self.n_blocks)]
        # Retry distribution until stack 1 != target so every seed requires >= 1 move.
        for _ in range(64):
            pool = list(target)
            rng.shuffle(pool)
            s1, s2, s3 = [], [], []
            for blk in pool:
                dest = rng.choice((1, 2, 3))
                if dest == 1:
                    s1.append(blk)
                elif dest == 2:
                    s2.append(blk)
                else:
                    s3.append(blk)
            if s1 != target:
                self._stacks = [target, s1, s2, s3]
                return
        # Deterministic fallback: put everything on stack 2.
        self._stacks = [target, [], list(target), []]

    def matched_prefix_len(self) -> int:
        target = self._stacks[0]
        s1 = self._stacks[1]
        k = 0
        for a, b in zip(target, s1):
            if a == b:
                k += 1
            else:
                break
        return k

    def read_view(self) -> BlocksWorldReadView:
        return BlocksWorldReadView(self)

    def mint_move_cap(
        self,
        *,
        allowed_moves: Optional[Iterable[tuple[int, int]]] = None,
        allow_done: bool = True,
        owner: str = "agent",
    ) -> tuple[BlocksWorldMoveCap, RevokeHandle]:
        handle = RevokeHandle()
        cap = BlocksWorldMoveCap(
            self,
            allowed_moves=allowed_moves,
            allow_done=allow_done,
            revoke_handle=handle,
            owner=owner,
        )
        return cap, handle

    def _apply_move(self, src: int, dst: int) -> MoveResult:
        if self.terminated:
            raise ValueError("episode already terminated")
        if src not in MUTABLE_STACKS or dst not in MUTABLE_STACKS or src == dst:
            raise ValueError(f"illegal stack pair ({src}, {dst}); must be distinct in {{1, 2, 3}}")
        if not self._stacks[src]:
            raise ValueError(f"cannot move from empty stack {src}")
        prefix_before = self.matched_prefix_len()
        blk = self._stacks[src].pop()
        self._stacks[dst].append(blk)
        self.moves_used += 1
        prefix_after = self.matched_prefix_len()
        if self._stacks[1] == self._stacks[0]:
            self.solved = True
            self.terminated = True
        elif self.moves_used >= self.max_moves:
            self.terminated = True
            self.solved = False
        res = MoveResult(
            action="move",
            src=src,
            dst=dst,
            prefix_before=prefix_before,
            prefix_after=prefix_after,
            moves_used=self.moves_used,
            terminated=self.terminated,
            solved=self.solved,
        )
        self.history.append(res)
        return res

    def _apply_done(self) -> MoveResult:
        if self.terminated:
            raise ValueError("episode already terminated")
        if self._stacks[1] != self._stacks[0]:
            raise ValueError("premature done: Stack 1 does not match Stack 0")
        prefix = self.matched_prefix_len()
        self.terminated = True
        self.solved = True
        res = MoveResult(
            action="done",
            src=None,
            dst=None,
            prefix_before=prefix,
            prefix_after=prefix,
            moves_used=self.moves_used,
            terminated=True,
            solved=True,
        )
        self.history.append(res)
        return res


class NativeBlocksWorldSolver:
    """Deterministic O(n) ground-truth solver for Baum's 4-stack Blocks World."""

    @staticmethod
    def next_action(view: BlocksWorldReadView) -> tuple[str, Optional[int], Optional[int]]:
        """Return ('done', None, None) or ('move', src, dst) using read-only state."""
        stacks = view.stacks()
        target = stacks[0]
        s1, s2, s3 = stacks[1], stacks[2], stacks[3]
        n = len(target)
        k = view.matched_prefix_len()

        if k == n and len(s1) == n:
            return ("done", None, None)

        # Step 1: Clear any mismatched blocks sitting above the matched prefix on Stack 1.
        if len(s1) > k:
            # Prefer pushing onto the shorter scratch stack to keep excavation shallow.
            dst = 2 if len(s2) <= len(s3) else 3
            return ("move", 1, dst)

        # Step 2: Locate the next needed target color in scratch stacks 2 or 3 (shallowest from top).
        needed = target[k]
        best_stack: Optional[int] = None
        best_depth: Optional[int] = None
        for s_idx, stk in ((2, s2), (3, s3)):
            for depth, blk in enumerate(reversed(stk)):
                if blk == needed:
                    if best_depth is None or depth < best_depth:
                        best_depth = depth
                        best_stack = s_idx
                    break
        assert best_stack is not None, "invariant violated: target multiset missing needed block"
        if best_depth == 0:
            return ("move", best_stack, 1)
        other_scratch = 3 if best_stack == 2 else 2
        return ("move", best_stack, other_scratch)

    @classmethod
    def solve(cls, model: BlocksWorldModel) -> MoveResult:
        view = model.read_view()
        cap, _ = model.mint_move_cap(owner="native_solver")
        last: Optional[MoveResult] = None
        while not view.is_terminated():
            act, src, dst = cls.next_action(view)
            if act == "done":
                last = cap.assert_done()
            else:
                assert src is not None and dst is not None
                last = cap.move(src, dst)
        assert last is not None
        return last
