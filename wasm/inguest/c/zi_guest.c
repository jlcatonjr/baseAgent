/* wasm/inguest/c/zi_guest.c — the c-zi in-guest component's model TU (world model-guest).
 * The UNCHANGED port source ports/c/zi_traders.c is compiled here with -DBA_TRANSPORT_DECIDER (its decisions go to
 * the decider; core/ba_augmented.h) and its main renamed out of the way; run(args) (wasm/inguest/common/
 * decider_transport.c) calls the port's own augmented entry zi_augmented(argc, argv) through
 * ba_guest_model_entry. Build: wasm/scripts/build-inguest-c.sh. */
#define main ba_native_main_unused   /* the native CLI dispatcher; unreachable from run(), removed by wasm-ld GC */
#include "zi_traders.c"
#undef main

int ba_guest_model_entry(int argc, char **argv);
int ba_guest_model_entry(int argc, char **argv) { return zi_augmented(argc, argv); }
