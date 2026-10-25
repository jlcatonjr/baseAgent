--8<-- "docs/glossary.md"

## Terms used on this site

| Term | Meaning |
|---|---|
| **agent** | An object with state and a `step()` the scheduler calls. It reaches the world only through its endowment. |
| **capability** | A handle that grants one narrow authority through its methods, such as a neighbourhood view or a random-number stream. |
| **endowment** | The set of capabilities an agent was granted when it was made: its entire authority. |
| **grant** | What the model does when it puts a capability into an agent's endowment. |
| **reach** | What an agent does when it asks for a capability by name (`agent.cap(name)`); a name it was not granted throws `CapabilityError`. |
| **authority root** | The model: it owns the world and decides what each agent is granted. Capabilities flow from it to the agents, never sideways. |
| **census** | A capability that answers with counts about the neighbourhood, never with the neighbours themselves. |
| **facet** | A read-only copy of a neighbour's id and the attributes the model chose to expose (`locale_for(..., expose=...)`). |
| **augmentation** | Adding an LLM capability (`model`) to an agent's endowment. The agent's class does not change. |
| **plain agent** | An agent with no augmentation: no LLM, no mediation, no confinement cost. |
| **stand-in** | Something the API explorer makes itself to show an idea, such as the sandbox's `model` handle; never part of a model. |
| **regression-identical** | A change produced byte-identical output before and after, for the stated commands and seeds. |

