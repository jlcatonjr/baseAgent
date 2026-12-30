"""Capability-Partitioned & Random-Start Towers of Hanoi on the baseAgent POLA core.

Designed as a memorization-resistant planning benchmark where POLA capability
partitioning structurally requires multi-team coordination:
  * Standard 3 pegs ("A", "B", "C") and `n_disks` disks (1 = smallest .. n = largest).
  * Goal: all disks stacked on peg "C".
  * Supports deterministic random valid mid-game start states (`random_start=True`)
    to prevent LLM recitation of standard start sequences.
  * `HanoiDiskCap(allowed_disks)` restricts each sub-team to moving only its assigned
    disk subset (e.g., Small-Disk Team: disks 1..k; Large-Disk Team: disks k+1..n),
    so neither sub-team can solve the puzzle alone.
  * `NativeHanoiSolver` computes the exact shortest-path move and exact remaining
    optimal distance `d*` from ANY valid configuration in O(n) time.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from baseagent import Capability, Model
from models.blocks_world import RevokeHandle

PEGS: tuple[str, str, str] = ("A", "B", "C")


@dataclass(frozen=True)
class HanoiMoveResult:
    """Immutable record of a Towers of Hanoi move."""

    disk: int
    src: str
    dst: str
    optimal_dist_before: int
    optimal_dist_after: int
    moves_used: int
    terminated: bool
    solved: bool


def optimal_distance(pegs: dict[str, tuple[int, ...]], n_disks: int, target: str = "C") -> int:
    """Exact shortest-path distance to move all disks onto `target` from any valid state."""
    pos: dict[int, str] = {}
    for p, stk in pegs.items():
        for d in stk:
            pos[d] = p

    dist = 0
    cur_target = target
    for d in range(n_disks, 0, -1):
        p = pos[d]
        if p != cur_target:
            dist += 1 << (d - 1)
            # Remaining smaller disks must gather on the auxiliary peg before d moves.
            cur_target = next(x for x in PEGS if x != p and x != cur_target)
    return dist


class HanoiReadView(Capability):
    """Read-only POLA view of a HanoiModel."""

    __slots__ = ("_model",)

    def __init__(self, model: "HanoiModel") -> None:
        self._model = model

    def pegs(self) -> dict[str, tuple[int, ...]]:
        return {p: tuple(self._model._pegs[p]) for p in PEGS}

    def n_disks(self) -> int:
        return self._model.n_disks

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

    def optimal_distance(self) -> int:
        return optimal_distance(self.pegs(), self._model.n_disks)

    def legal_moves(self) -> tuple[tuple[str, str], ...]:
        if self._model.terminated:
            return ()
        moves: list[tuple[str, str]] = []
        for s in PEGS:
            if not self._model._pegs[s]:
                continue
            top_s = self._model._pegs[s][-1]
            for d in PEGS:
                if d == s:
                    continue
                if not self._model._pegs[d] or self._model._pegs[d][-1] > top_s:
                    moves.append((s, d))
        return tuple(moves)

    def render_text(self, *, allowed_disks: Optional[Iterable[int]] = None) -> str:
        lines = [
            f"Hanoi (n={self._model.n_disks}, moves={self._model.moves_used}/{self._model.max_moves}, "
            f"goal=all on C)"
        ]
        for p in PEGS:
            stk = " ".join(str(d) for d in self._model._pegs[p]) or "(empty)"
            lines.append(f"  Peg {p} (bottom->top): {stk}")
        recent = self._model.history[-3:]
        if recent:
            rec_str = ", ".join(f"disk {r.disk} {r.src}->{r.dst}" for r in recent)
            lines.append(f"  Recent moves (last 3): {rec_str}")
        allowed_set = None if allowed_disks is None else frozenset(allowed_disks)
        legal_desc: list[str] = []
        for s, d in self.legal_moves():
            disk = self._model._pegs[s][-1]
            if allowed_set is not None and disk not in allowed_set:
                continue
            legal_desc.append(f"{s}->{d} (disk {disk})")
        lines.append(f"  Your legal moves: {', '.join(legal_desc) or '(none)'}")
        return "\n".join(lines)


class HanoiDiskCap(Capability):
    """Attenuated, revocable write capability permitting moves only for `allowed_disks`."""

    __slots__ = ("_model", "_allowed_disks", "_revoke_handle", "_owner")

    def __init__(
        self,
        model: "HanoiModel",
        *,
        allowed_disks: Optional[Iterable[int]] = None,
        revoke_handle: Optional[RevokeHandle] = None,
        owner: str = "agent",
    ) -> None:
        self._model = model
        self._allowed_disks = (
            frozenset(range(1, model.n_disks + 1))
            if allowed_disks is None
            else frozenset(allowed_disks)
        )
        self._revoke_handle = revoke_handle if revoke_handle is not None else RevokeHandle()
        self._owner = owner

    @property
    def owner(self) -> str:
        return self._owner

    @property
    def allowed_disks(self) -> frozenset[int]:
        return self._allowed_disks

    def move(self, src: str, dst: str) -> HanoiMoveResult:
        if self._revoke_handle.revoked:
            raise PermissionError(f"HanoiDiskCap for {self._owner!r} has been revoked")
        if src not in PEGS or dst not in PEGS or src == dst:
            raise ValueError(f"illegal peg pair ({src!r}, {dst!r})")
        if not self._model._pegs[src]:
            raise ValueError(f"peg {src!r} is empty")
        disk = self._model._pegs[src][-1]
        if disk not in self._allowed_disks:
            raise PermissionError(
                f"capability for {self._owner!r} cannot move disk {disk} "
                f"(allowed: {sorted(self._allowed_disks)})"
            )
        return self._model._apply_move(src, dst)


class HanoiModel(Model):
    """Towers of Hanoi environment on the baseAgent POLA core."""

    def __init__(
        self,
        n_disks: int = 4,
        *,
        random_start: bool = True,
        max_moves: Optional[int] = None,
        seed: int = 0,
    ) -> None:
        if n_disks < 2:
            raise ValueError("n_disks must be >= 2")
        super().__init__(seed=seed)
        self.n_disks = n_disks
        self.random_start = random_start
        self._pegs: dict[str, list[int]] = {"A": [], "B": [], "C": []}
        self._init_pegs()
        self.initial_optimal_distance = optimal_distance(
            {p: tuple(s) for p, s in self._pegs.items()}, self.n_disks
        )
        self.max_moves = (
            max_moves if max_moves is not None else max(2 * self.initial_optimal_distance, (1 << n_disks))
        )
        self.moves_used = 0
        self.terminated = False
        self.solved = False
        self.history: list[HanoiMoveResult] = []

    def _init_pegs(self) -> None:
        if not self.random_start:
            self._pegs = {"A": list(range(self.n_disks, 0, -1)), "B": [], "C": []}
            return
        rng = self.rng_substream("hanoi_init")
        for _ in range(64):
            pegs: dict[str, list[int]] = {"A": [], "B": [], "C": []}
            # Place largest disk first so every generated configuration is guaranteed valid.
            for d in range(self.n_disks, 0, -1):
                pegs[rng.choice(PEGS)].append(d)
            if len(pegs["C"]) != self.n_disks:
                self._pegs = pegs
                return
        self._pegs = {"A": list(range(self.n_disks, 0, -1)), "B": [], "C": []}

    def read_view(self) -> HanoiReadView:
        return HanoiReadView(self)

    def mint_disk_cap(
        self,
        *,
        allowed_disks: Optional[Iterable[int]] = None,
        owner: str = "agent",
    ) -> tuple[HanoiDiskCap, RevokeHandle]:
        handle = RevokeHandle()
        cap = HanoiDiskCap(
            self,
            allowed_disks=allowed_disks,
            revoke_handle=handle,
            owner=owner,
        )
        return cap, handle

    def _apply_move(self, src: str, dst: str) -> HanoiMoveResult:
        if self.terminated:
            raise ValueError("episode already terminated")
        if src not in PEGS or dst not in PEGS or src == dst:
            raise ValueError(f"illegal peg pair ({src!r}, {dst!r})")
        if not self._pegs[src]:
            raise ValueError(f"peg {src!r} is empty")
        disk = self._pegs[src][-1]
        if self._pegs[dst] and self._pegs[dst][-1] < disk:
            raise ValueError(
                f"illegal move: cannot place disk {disk} onto smaller disk {self._pegs[dst][-1]} on peg {dst}"
            )
        dist_before = optimal_distance({p: tuple(s) for p, s in self._pegs.items()}, self.n_disks)
        self._pegs[src].pop()
        self._pegs[dst].append(disk)
        self.moves_used += 1
        dist_after = optimal_distance({p: tuple(s) for p, s in self._pegs.items()}, self.n_disks)
        if len(self._pegs["C"]) == self.n_disks:
            self.solved = True
            self.terminated = True
        elif self.moves_used >= self.max_moves:
            self.terminated = True
        res = HanoiMoveResult(
            disk=disk,
            src=src,
            dst=dst,
            optimal_dist_before=dist_before,
            optimal_dist_after=dist_after,
            moves_used=self.moves_used,
            terminated=self.terminated,
            solved=self.solved,
        )
        self.history.append(res)
        return res


class NativeHanoiSolver:
    """Exact shortest-path solver for any valid Towers of Hanoi state."""

    @staticmethod
    def next_move(view: HanoiReadView, target: str = "C") -> tuple[str, str]:
        pegs = view.pegs()
        n = view.n_disks()
        pos: dict[int, str] = {}
        for p, stk in pegs.items():
            for d in stk:
                pos[d] = p

        # Trace top-down from largest disk to find the exact next disk to move.
        cur_target = target
        move_disk: Optional[int] = None
        move_src: Optional[str] = None
        move_dst: Optional[str] = None
        for d in range(n, 0, -1):
            p = pos[d]
            if p != cur_target:
                move_disk = d
                move_src = p
                move_dst = cur_target
                cur_target = next(x for x in PEGS if x != p and x != cur_target)
        assert move_disk is not None and move_src is not None and move_dst is not None
        return (move_src, move_dst)

    @classmethod
    def solve(cls, model: HanoiModel) -> HanoiMoveResult:
        view = model.read_view()
        cap, _ = model.mint_disk_cap(owner="native_solver")
        last: Optional[HanoiMoveResult] = None
        while not view.is_terminated():
            src, dst = cls.next_move(view)
            last = cap.move(src, dst)
        assert last is not None
        return last
