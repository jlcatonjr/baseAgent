# Design: sealed tool calling for the script-prompt battery's RNG-tool arm

*27 October 2026, alignment branch. Status: implemented in `augment/backends/tool_chat.py` (`ToolChat`, `OfferBackend` for S1, `FinishBackend` for S2)
with `tool_max_tokens` = 48; this note is the design record. `ToolChatBackend.answer_with_tools` below was implemented
as `ToolChat.offer`/`finish`, with the caller running the tool between them. Jim's decisions: the
model runs the ZI rule's script; an RNG tool, switchable on and off, that is the non-LLM agents' own tool (imported,
not reimplemented); build native tool calling next on the branch.*

## Problem

`ChatBackend` (`augment/backends/openrouter.py`) seals every request. At construction it freezes the canonical bytes of
the prompt-free settings merged with one declared prompt shape, `{"messages": [{"role": "user", "content": <prompt>}]}`.
`_post` refuses any body that differs from them. A tool exchange needs two requests with different shapes:

1. the prompt, with the tool offered;
2. if the model calls the tool, the prompt, the model's tool call and the tool's result, sent back for the final answer.

Adding `tools` to a body today is refused, which is correct.

## Design: `ToolChatBackend(ChatBackend)`

**Profile.** Three new optional keys, accepted only by `ToolChatBackend` (`ChatBackend` keeps refusing them):

- `tools`: the OpenAI-format function list, JSON-plain. It is sealed, so the offered tools cannot change after
  construction.
- `tool_choice`: `"auto"`, sealed.
- `tool_max_tokens`: the `max_tokens` of the first request, which must leave room for a tool call (about 30 tokens).
  It is a recorded deviation from the 8-token standard. The final request keeps the profile's `max_tokens` (8).

`check_profile` additionally requires `tools` and `tool_choice` in the pinned endpoint's `supported_parameters`. The
two endpoints in use list both, and their frozen snapshots record it.

**Two sealed shapes.** Both are frozen at construction; each request must equal its shape's frozen bytes once its
prompt-derived values are stripped:

- **S1** (offer): the settings with `max_tokens = tool_max_tokens`, plus `tools` and `tool_choice`, plus
  `messages: [user]`.
- **S2** (finish): the settings with the profile's `max_tokens`, plus `tools` and `tool_choice`, plus
  `messages: [user, assistant with one tool_call, tool]`.

The only prompt-derived values (data, not settings) are:
- `messages[0].content`: the prompt;
- `messages[1].tool_calls[0].id`, `.function.name` and `.function.arguments`: the model's call, echoed back;
- `messages[2].tool_call_id` and `messages[2].content`: the tool's result.

The roles, the message count, the single tool call, the tools and every sampling setting are sealed.

**`answer_with_tools(prompt, tool_exec)`:**

1. Send S1.
2. If the reply has no tool call, it is the answer.
3. If it has exactly one tool call to an offered name, run `tool_exec(name, args)`, send S2 with the result, and
   return S2's reply.
4. More than one tool call, an unoffered name, malformed arguments, a second round of tool calls, or any
   `tool_exec` error is an error: the caller records no quote.

The method returns the final `Reply`, with `meta` covering both requests (tokens and cost summed, and both providers
recorded) plus a `tool_calls` record: the name, the arguments and the result.

**Seeds.** Both requests use the bound call identity's seed (the same seed). This is recorded, so a replay can rebuild
both requests.

**Spend.** The battery reserves before each request (S1, then S2 if needed), at the request's own `max_tokens`, and
settles each one.

## The tool

`rng_randint(a, b)`: `tool_exec` parses `{"a": int, "b": int}`, refuses anything else, and calls
`script_prompt.rng_tool(trader, a, b)`. That runs `trader.cap('rng').randint(a, b)` on the trader's own MT19937
substream, the capability and method the ZI rule calls, and refuses bounds outside the menu's index range. Checked
offline: 1,500 of 1,500 draws identical to ZI-C's.

The tool's arguments come from the model, unlike `request_value_with_tool`'s parameterless tools. They are
bounds-checked integers that select only an index the rule itself could draw. The model can neither choose which
stream is used nor read it.

## Tests (offline, scripted transport)

- S1 and S2 bodies equal their frozen shapes, and any drift is refused before the transport: an extra message, a
  changed tool, a changed `max_tokens`, a second tool call.
- `ChatBackend` still refuses the three new keys, and its frozen bytes for existing profiles are unchanged, so
  Experiment 1's `params_digest` values do not move.
- A tool call with bad arguments, an unoffered name or two calls gives no quote, with no S2 sent.
- Drawing through the tool reproduces ZI-C's draws on the same seeds.
- The key is scrubbed from every error and from `meta`.

## Out of scope

Experiment 1 and its production layer are untouched. `ToolChatBackend` is opt-in, and nothing existing constructs it.
The uniformity manifest is not edited: the battery records the tool arm's `tool_max_tokens` deviation in its own
`run_info.json`.
