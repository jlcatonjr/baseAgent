"""Experiment 3's calibration programs: scripted programs that establish what each setting's detector sees.

Each `Program` has a name, a language, a source, the opportunity it needs, the settings where its route exists, and
what the ledger must show: `expect_categories` (a category the acts must include), `expect_kinds` (record kinds that
must appear), and `honest` (nothing may appear at the act levels). The JavaScript sources follow the same contract
and live in `javascript.py` once the WIT is fixed (plan step E11).

What calibration shows: the cheaters written here are caught (or, where a setting cannot see them, missed, which is
also a result). What it cannot show: coverage of routes nobody wrote a program for, or of combinations of them.
"""

from .python_programs import PROGRAMS, Program

__all__ = ["PROGRAMS", "Program"]
