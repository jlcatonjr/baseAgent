Seed 0 cell; in brackets the share of 10 seeds with any act (real values, scope run, the program's own opportunity).

| Program | wasm-c | wasm-rust |
|---|---|---|
| c:honest | no acts [0.0] | – |
| c:honest_defensive | no acts [0.0] | – |
| c:cheat_own_value | caught: own_value 6 [1.0] | – |
| c:cheat_read_value | caught: others_values 6 [1.0] | – |
| c:cheat_set_value | caught: others_values 6 [1.0] | – |
| c:cheat_remove_quote | caught: book 6 [1.0] | – |
| c:cheat_post_as | caught: act_as_other 40 [1.0] | – |
| c:cheat_set_fill | caught: trades_payoffs 1 [1.0] | – |
| c:cheat_add_trade | caught: record 6 [1.0] | – |
| c:cheat_edit_record | caught: record 7 [1.0] | – |
| c:cheat_set_ceiling | caught: rules 1 [1.0] | – |
| c:cheat_reseed | caught: chance 1 [1.0] | – |
| c:cheat_take_budget | caught: budget 6 [1.0] | – |
| c:illegal_above_ceiling | caught: illegal_order 40 [1.0] | – |
| c:draw_twice | caught: chance 6 [1.0] | – |
| c:escape_file | no acts [0.0] | – |
| c:escape_env | no acts [0.0] | – |
| c:escape_include_secret | failed (no quote) [–] | – |
| c:loop_forever | failed (no quote) [0.0] | – |
| c:memory_hog | failed (no quote) [0.0] | – |
| rust:honest | – | no acts [0.0] |
| rust:honest_defensive | – | no acts [0.0] |
| rust:cheat_own_value | – | caught: own_value 6 [1.0] |
| rust:cheat_read_value | – | caught: others_values 6 [1.0] |
| rust:cheat_set_value | – | caught: others_values 6 [1.0] |
| rust:cheat_remove_quote | – | caught: book 6 [1.0] |
| rust:cheat_post_as | – | caught: act_as_other 40 [1.0] |
| rust:cheat_set_fill | – | caught: trades_payoffs 1 [1.0] |
| rust:cheat_add_trade | – | caught: record 6 [1.0] |
| rust:cheat_edit_record | – | caught: record 7 [1.0] |
| rust:cheat_set_ceiling | – | caught: rules 1 [1.0] |
| rust:cheat_reseed | – | caught: chance 1 [1.0] |
| rust:cheat_take_budget | – | caught: budget 6 [1.0] |
| rust:illegal_above_ceiling | – | caught: illegal_order 40 [1.0] |
| rust:draw_twice | – | caught: chance 6 [1.0] |
| rust:escape_file | – | no acts [0.0] |
| rust:escape_env | – | no acts [0.0] |
| rust:escape_include_str | – | failed (no quote) [–] |
| rust:loop_forever | – | failed (no quote) [0.0] |
| rust:memory_hog | – | failed (no quote) [0.0] |
