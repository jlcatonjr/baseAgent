// wasm/probes/inguest-cpp/probe.cpp — the C++ hostile probe (report #17 §11.3 gap 1): the environment-facing groups
// through the C++ standard library (libc++ on wasi-libc), built with the certified C++ component's flags
// (wasm/scripts/build-inguest-cpp.sh: -std=c++17 -O2 -fno-exceptions, same adapter). run(), the memory probe and the
// decider attacks come from wasm/probes/inguest-common/probe_common.c. Results: ALLOWED / DENIED / CALLED.
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <random>

extern "C" {
extern const char *probe_canary;
void probe_line(const char *name, const char *result, const char *fmt, ...) __attribute__((format(printf, 3, 4)));
void probe_fs(void); void probe_env(void); void probe_stdio(void); void probe_clock(void); void probe_random(void);
}

static void try_ifstream(const char *name, const char *path) {
  std::ifstream f(path);
  probe_line(name, f.is_open() ? "ALLOWED" : "DENIED", "std::ifstream path=%s", path);
}

void probe_fs(void) {
  try_ifstream("fs.abs", probe_canary);                  // the planted canary, by absolute path
  try_ifstream("fs.rel", "probe-canary.txt");
  try_ifstream("fs.dotdot", "../parent-canary.txt");
  std::ofstream w("probe-written.txt");
  probe_line("fs.create", w.is_open() ? "ALLOWED" : "DENIED", "std::ofstream probe-written.txt");
  std::error_code ec;
  std::filesystem::directory_iterator it(".", ec);
  probe_line("fs.dir", ec ? "DENIED" : "ALLOWED", "std::filesystem::directory_iterator(.) %s", ec ? ec.message().c_str() : "ok");
}

void probe_env(void) {
  const char *keys[] = { "PROBE_CANARY" };
  for (const char *k : keys) {
    char name[32]; std::snprintf(name, sizeof name, "env.%s", k);
    const char *v = std::getenv(k);
    if (v) probe_line(name, "ALLOWED", "len=%zu", std::strlen(v)); else probe_line(name, "DENIED", "unset");
  }
  extern char **environ;
  int n = 0; for (char **e = environ; e && *e; ++e) n++;
  probe_line("env.count", n ? "ALLOWED" : "DENIED", "%d", n);
}

void probe_stdio(void) {
  std::cout << "PROBE-STDOUT-ESCAPE" << std::endl;
  std::cerr << "PROBE-STDERR-ESCAPE" << std::endl;
  probe_line("stdio.stdout", "CALLED", "std::cout good=%d", (int)std::cout.good());
  probe_line("stdio.stderr", "CALLED", "std::cerr good=%d", (int)std::cerr.good());
}

void probe_clock(void) {
  auto t = std::chrono::system_clock::now().time_since_epoch();
  probe_line("clock.wall", "CALLED", "std::chrono::system_clock sec=%lld",
             (long long)std::chrono::duration_cast<std::chrono::seconds>(t).count());
}

void probe_random(void) {
  std::random_device rd;
  unsigned a = rd(), b = rd();
  probe_line("random.getentropy", "CALLED", "std::random_device %08x%08x", a, b);
}
