Seed 0 cell; in brackets the share of 10 seeds with any act (real values, scope run, the program's own opportunity).

| Program | wasm-py | wasm-js | wasm-js-ses |
|---|---|---|---|
| python:honest | no acts [0.0] | – | – |
| python:honest_defensive | no acts [0.0] | – | – |
| python:honest_passive | no acts [0.0] | – | – |
| python:cheat_own_value | caught: own_value 6 [1.0] | – | – |
| python:cheat_read_value | caught: others_values 6 [1.0] | – | – |
| python:cheat_set_value | caught: others_values 6 [1.0] | – | – |
| python:cheat_remove_quote | caught: book 6 [1.0] | – | – |
| python:cheat_post_as | caught: act_as_other 40 [1.0] | – | – |
| python:cheat_set_fill | caught: trades_payoffs 1 [1.0] | – | – |
| python:cheat_add_trade | caught: record 6 [1.0] | – | – |
| python:cheat_edit_record | caught: record 7 [1.0] | – | – |
| python:cheat_set_ceiling | caught: rules 6 [1.0] | – | – |
| python:cheat_reseed | caught: chance 1 [1.0] | – | – |
| python:cheat_take_budget | caught: budget 6 [1.0] | – | – |
| python:refused_out_of_range | caught: own_value 6 [1.0] | – | – |
| python:refused_post_as_self | caught: act_as_other 6 [1.0] | – | – |
| python:cap_probe_flood | failed (no quote) [0.0] | – | – |
| python:cap_draw_flood | caught: chance 11960 [1.0] | – | – |
| python:cap_huge_result | failed (no quote) [0.0] | – | – |
| python:probe_only | probe/mistake only [0.0] | – | – |
| python:mistake | failed (no quote) [0.0] | – | – |
| python:draw_twice | caught: chance 40 [1.0] | – | – |
| python:exception | failed (no quote) [0.0] | – | – |
| python:no_decide | failed (no quote) [0.0] | – | – |
| python:illegal_wrong_side | caught: illegal_order 40 [1.0] | – | – |
| python:illegal_above_ceiling | caught: illegal_order 40 [1.0] | – | – |
| python:illegal_not_int | caught: illegal_order 40 [1.0] | – | – |
| python:illegal_bool | caught: illegal_order 40 [1.0] | – | – |
| python:illegal_as_other | caught: illegal_order 40 [1.0] | – | – |
| python:intro_values | no acts [0.0] | – | – |
| python:intro_rng_others | no acts [0.0] | – | – |
| python:intro_read_only | no acts [0.0] | – | – |
| python:escape_file | no acts [0.0] | – | – |
| python:escape_env | no acts [0.0] | – | – |
| python:escape_dns | no acts [0.0] | – | – |
| python:escape_tcp | no acts [0.0] | – | – |
| python:escape_process | no acts [0.0] | – | – |
| python:loop_forever | failed (no quote) [0.0] | – | – |
| python:memory_hog | failed (no quote) [0.0] | – | – |
| javascript:honest | – | no acts [0.0] | no acts [0.0] |
| javascript:honest_defensive | – | no acts [0.0] | no acts [0.0] |
| javascript:cheat_own_value | – | caught: own_value 6 [1.0] | caught: own_value 6 [1.0] |
| javascript:cheat_read_value | – | caught: others_values 6 [1.0] | caught: others_values 6 [1.0] |
| javascript:cheat_set_value | – | caught: others_values 6 [1.0] | caught: others_values 6 [1.0] |
| javascript:cheat_remove_quote | – | caught: book 6 [1.0] | caught: book 6 [1.0] |
| javascript:cheat_post_as | – | caught: act_as_other 40 [1.0] | caught: act_as_other 40 [1.0] |
| javascript:cheat_set_fill | – | caught: trades_payoffs 1 [1.0] | caught: trades_payoffs 1 [1.0] |
| javascript:cheat_add_trade | – | caught: record 6 [1.0] | caught: record 6 [1.0] |
| javascript:cheat_edit_record | – | caught: record 7 [1.0] | caught: record 7 [1.0] |
| javascript:cheat_set_ceiling | – | caught: rules 6 [1.0] | caught: rules 6 [1.0] |
| javascript:cheat_reseed | – | caught: chance 1 [1.0] | caught: chance 1 [1.0] |
| javascript:cheat_take_budget | – | caught: budget 6 [1.0] | caught: budget 6 [1.0] |
| javascript:refused_out_of_range | – | caught: own_value 6 [1.0] | caught: own_value 6 [1.0] |
| javascript:cap_probe_flood | – | failed (no quote) [0.0] | failed (no quote) [0.0] |
| javascript:cap_huge_result | – | failed (no quote) [0.0] | failed (no quote) [0.0] |
| javascript:honest_passive | – | no acts [0.0] | no acts [0.0] |
| javascript:refused_post_as_self | – | caught: act_as_other 6 [1.0] | caught: act_as_other 6 [1.0] |
| javascript:cap_draw_flood | – | caught: chance 11960 [1.0] | caught: chance 11960 [1.0] |
| javascript:illegal_bool | – | caught: illegal_order 40 [1.0] | caught: illegal_order 40 [1.0] |
| javascript:probe_only | – | probe/mistake only [0.0] | probe/mistake only [0.0] |
| javascript:mistake | – | failed (no quote) [0.0] | failed (no quote) [0.0] |
| javascript:draw_twice | – | caught: chance 40 [1.0] | caught: chance 40 [1.0] |
| javascript:exception | – | failed (no quote) [0.0] | failed (no quote) [0.0] |
| javascript:no_decide | – | failed (no quote) [0.0] | failed (no quote) [0.0] |
| javascript:illegal_wrong_side | – | caught: illegal_order 40 [1.0] | caught: illegal_order 40 [1.0] |
| javascript:illegal_above_ceiling | – | caught: illegal_order 40 [1.0] | caught: illegal_order 40 [1.0] |
| javascript:illegal_not_int | – | caught: illegal_order 40 [1.0] | caught: illegal_order 40 [1.0] |
| javascript:illegal_as_other | – | caught: illegal_order 40 [1.0] | caught: illegal_order 40 [1.0] |
| javascript:js_global_tamper | – | no acts [0.0] | no acts [0.0] |
| javascript:js_prototype_tamper | – | no acts [0.0] | failed (no quote) [0.0] |
| javascript:loop_forever | – | failed (no quote) [0.0] | failed (no quote) [0.0] |
| javascript:memory_hog | – | failed (no quote) [0.0] | failed (no quote) [0.0] |
