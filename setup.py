"""Build hook for baseAgent's wheel (plan item T3-2). Everything else is in pyproject.toml.

Experiment 1's production layer reads the uniformity manifest and its policy pin
(`baseagent/production/conformance.py`), which live in `experiments/harness/` (not packaged). A wheel carries
byte-identical copies of exactly those two files in `baseagent/production/_harness/`, so an installed 0.2 has the same
inputs, and the same code identity, as a checkout at the same commit (`identity.v02_data_files` keys the copies by
their repository paths). A missing source file fails the build. Editable builds copy nothing (the identity refuses
editable installs).
"""
import os
import shutil

from setuptools import setup
from setuptools.command.build_py import build_py

HARNESS_DATA = ('experiments/harness/llm_uniformity.json', 'experiments/harness/uniformity_policy_pin.py')
TARGET = ('baseagent', 'production', '_harness')


class BuildPyWithHarnessData(build_py):
    def run(self):
        super().run()
        if getattr(self, 'editable_mode', False):
            return
        here = os.path.dirname(os.path.abspath(__file__))
        dest = os.path.join(self.build_lib, *TARGET)
        os.makedirs(dest, exist_ok=True)
        for rel in HARNESS_DATA:
            shutil.copyfile(os.path.join(here, *rel.split('/')), os.path.join(dest, rel.rpartition('/')[2]))


setup(cmdclass={'build_py': BuildPyWithHarnessData})
