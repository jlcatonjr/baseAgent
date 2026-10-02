/* wasm/inguest/c/schelling_guest.c — the c-schelling in-guest component's model TU (world model-guest).
 * The UNCHANGED port source ports/c/schelling.c is compiled here with -DBA_TRANSPORT_DECIDER (its decisions go to
 * the decider; core/ba_augmented.h) and its main renamed out of the way; run(args) (wasm/inguest/common/
 * decider_transport.c) calls the port's own augmented entry schelling_augmented(argc, argv) through
 * ba_guest_model_entry. Build: wasm/scripts/build-inguest-c.sh. */
#define main ba_native_main_unused   /* the native CLI dispatcher; unreachable from run(), removed by wasm-ld GC */
#include "schelling.c"
#undef main

int ba_guest_model_entry(int argc, char **argv);
int ba_guest_model_entry(int argc, char **argv) { return schelling_augmented(argc, argv); }
