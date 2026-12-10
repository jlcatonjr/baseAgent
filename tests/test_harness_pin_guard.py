"""Guard (P2 item 5, internal hygiene): Kevin Vallier's Experiment 1 pins nine harness files at commit 7cc1600
(`Projects/AgenticCapital/experiment1/sim/ac_sim.py` HARNESS_FILES). Of these, only `augment/manager.py` may change
(additively, A12 item 2). The other eight must stay byte-identical to 7cc1600. The sha256 values below were taken
from `git show 7cc1600:<file>` on 2026-09-29; the test needs no git checkout."""
import hashlib
import pathlib

import pytest

from baseagent._version import __version__

ROOT = pathlib.Path(__file__).resolve().parents[1]
# The guard protects the 0.1 line, the code Experiment 1's record was made with (v0.1.0 = 281a8de). On 0.2 the pinned
# files may change: Experiment 1 moves to 0.2 before its final runs, with a new code identity (integration plan T3-1,
# T5-1; decision D21). The 0.1 line keeps this test, and CI checks release/0.1 against v0.1.0 (tests.yml).
ON_01 = __version__.startswith("0.1")

PINNED_AT_7CC1600 = {
    "models/zi_traders.py": "9f81192c3b3b723475218b8a8c2a4ce4c5c5f1b85526d33c74ed0fae05b74364",
    "augment/llm_choice.py": "f319bfcef3e745ef26f0d86b6f994ea171262c094fd4092d41709252b06017c9",
    "augment/caveat.py": "e249092aa649bfcb232d93aee2e2d48f838f51c88b155ebfb468293d6c733d8b",
    "augment/harness.py": "07995ad9dfd3d8d300d70f78bae98a0f93c3f9bd7c9310cfb7ccb0f423f5a22f",
    "baseagent/agent.py": "5d3ae32460d774b3130f7e57445e32b91249beaef764b6e2634484eb6e40f296",
    "baseagent/capability.py": "08e129e0cbcd1ae7268710545ce4182270b17db38be390225861f47c6181c707",
    "baseagent/model.py": "725a60661ff10d3b070c6035ac6cd5999d3479cbd34fd5dee0372a8242d5aec5",
    "baseagent/scheduler.py": "4aa3175d609673da15dde3820556a8bc8880e968edc64530b784aeaf07ca9dd9",
}


@pytest.mark.skipif(not ON_01, reason="0.2 may change pinned files; release/0.1 keeps the guard (D21)")
def test_eight_pinned_harness_files_are_byte_identical_to_7cc1600():
    changed = [f for f, want in PINNED_AT_7CC1600.items()
               if hashlib.sha256((ROOT / f).read_bytes()).hexdigest() != want]
    assert not changed, f"pinned harness files changed since 7cc1600 (Kevin's CODE_ID would move): {changed}"


def test_manager_keeps_the_pre_existing_ask_surface():
    # manager.py may change only additively: the pre-A12 names and signatures still work.
    from augment.manager import Ask, AskError, CapabilityManager, ModelAccess  # noqa: F401
    a = Ask(True, "x", None)
    assert a.is_ok and a.value == "x" and a.error is None and a.meta is None
    assert Ask.ok("y").value == "y" and Ask.ok("y").meta is None
    assert Ask.err(AskError(AskError.RATE_LIMITED)).unwrap_or("d") == "d"
