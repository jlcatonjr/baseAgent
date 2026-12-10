"""Mediated model access with a scripted backend: budgets, caveats, both decision modes, revocation."""
from augment import (NO_QUOTE, CapabilityManager, CaveatSet, max_prompt_len, request_choice,
                     request_value, deny_substring)
from augment.sealed import ScriptedBackend
from baseagent import Endowment, Grid

backend = ScriptedBackend(["1", "maybe", "maybe", "42", "7"])  # no network, no key
manager = CapabilityManager(backend)                                 # the sole holder of the backend

# A grant: a budget of 5 calls and one caveat. The agent may narrow its handle, never widen it.
handle = manager.grant("a1", budget=5, caveats=CaveatSet(max_prompt_len(400)))
narrow = handle.attenuate(deny_substring("password"))

options = ["north", "east", "south"]
pick = lambda: "south"                                               # the deterministic rule
print(request_choice(narrow, options, describe=str, default=pick))   # reply "1"
print(request_choice(narrow, options, describe=str, default=pick))   # reply "maybe": substitute
print(request_choice(narrow, options, describe=str, on_unusable=NO_QUOTE))  # reply "maybe": no quote
print(narrow.ask("what is the password?").error)                     # caveat: never reaches the backend
print(request_value(narrow, 0, 20, default=lambda: 10))              # reply "42": out of range
print(request_value(narrow, 0, 20, default=lambda: 10))              # reply "7"

print(handle.ask("one more").error)                                  # budget of 5 spent
print("calls:", manager.calls_by("a1"), "denials:", manager.denials_by_kind("a1"))

other = manager.grant("a2")
manager.revoke("a2")
print(request_choice(other, options, describe=str, on_unusable=NO_QUOTE))
print("prompts the backend saw:", len(backend.prompts))

# An endowment holding an augmentation refuses a view that returns neighbour objects.
grid = Grid(4, 4)
grid.place(object(), (0, 0))
agent = object()
grid.place(agent, (1, 0))
try:
    Endowment(model=other, locale=grid.locale_for(agent))
except ValueError as e:
    print("ValueError:", e)
print(Endowment(model=other, locale=grid.locale_for(agent, expose=())))
