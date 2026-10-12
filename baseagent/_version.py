"""The single source of baseAgent's version (read by `pyproject.toml` as a dynamic attribute, imported by
`baseagent/__init__.py`). From a repository checkout this file wins over any installed metadata, because
`baseagent.__version__` is this constant, never `importlib.metadata.version(...)`."""

__version__ = "0.2.0.dev0"
