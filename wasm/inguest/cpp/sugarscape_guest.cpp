// wasm/inguest/cpp/sugarscape_guest.cpp — the cpp-sugarscape in-guest component's model TU (world model-guest).
// The UNCHANGED port source ports/cpp/src/sugarscape.cpp is compiled here with -DBA_TRANSPORT_DECIDER (its decisions
// go to the decider; include/baseagent/augmented.hpp, scheduler.hpp) and its main renamed out of the way; run(args)
// (wasm/inguest/common/decider_transport.c) calls the port's own run_augmented(argc, argv) through
// ba_guest_model_entry. Build: wasm/scripts/build-inguest-cpp.sh.
#define main ba_native_main_unused   // the native CLI dispatcher; unreachable from run(), removed by wasm-ld GC
#include "sugarscape.cpp"
#undef main

extern "C" int ba_guest_model_entry(int argc, char** argv) { return run_augmented(argc, argv); }
