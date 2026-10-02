/* wasm/inguest/c/sugarscape_guest.c — the c-sugarscape in-guest component's model TU (world model-guest).
 * The UNCHANGED port source ports/c/sugarscape.c is compiled here with -DBA_TRANSPORT_DECIDER (its decisions go to
 * the decider; core/ba_augmented.h) and its main renamed out of the way; run(args) (wasm/inguest/common/
 * decider_transport.c) calls the port's own augmented entry sugar_augmented(argc, argv) through
 * ba_guest_model_entry. Build: wasm/scripts/build-inguest-c.sh. */
#define main ba_native_main_unused   /* the native CLI dispatcher; unreachable from run(), removed by wasm-ld GC */
#include "sugarscape.c"
#undef main

int ba_guest_model_entry(int argc, char **argv);
int ba_guest_model_entry(int argc, char **argv) { return sugar_augmented(argc, argv); }
