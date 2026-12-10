"""augment.backends — package marker for reference backend SHAPES behind `ModelBackend`.

`reference_adapter.py` is a reference SHAPE an operator fills in; the real model/Goose backend and
its credentials are operator-supplied (OOB). `openrouter.py` is the canonical harness model access
for OpenRouter (A12): chat + decisions backends built from a frozen, snapshot-checked profile; its
key is operator-supplied at call time and never stored in code.
"""
