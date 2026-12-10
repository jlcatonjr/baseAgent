"""Script-mode plumbing shared by the LLM agents and their models (experimental since 1.2; `augment.script`).

Plain agents and prose runs pay one comparison: nothing here imports `augment`, and `script_options_from` imports
`augment.script` only when script mode is requested.
"""
from __future__ import annotations


class ScriptModeMixin:
    """For an LLM agent class with `script_options` and `last_script` slots: `prompt_style` is "prose" while
    `script_options` is None, else "script" (set by `augment.script.configure_agent`)."""

    __slots__ = ()

    @property
    def prompt_style(self) -> str:
        return "prose" if self.script_options is None else "script"

    def _init_script_markers(self) -> None:
        self.script_options = None
        self.last_script = None


def script_options_from(llm_prompt: str, llm_script, llm_agents):
    """A model's normalized script options, or None for prose (the default). Fail-closed via `check_style`."""
    if llm_prompt == "prose" and llm_script is None:
        return None
    from augment.script import check_style   # lazy: plain/prose runs never import it
    return check_style(llm_prompt, llm_script, llm_agents) or None


__all__ = ["ScriptModeMixin", "script_options_from"]
