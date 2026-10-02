/* wasm/probes/deny_probe.c — P0-DENY-PROBE: an "alarm-ring" wasm32-wasip1 COMMAND module that ATTEMPTS the
 * authorities a battery command module must not exercise, and reports each outcome on stdout.
 *
 * Reader: agents certifying the command-module route (plan tmp/by-week/2026-W40/wasm-in-guest-models.plan.md,
 * P0-DENY-PROBE). Built by wasm/scripts/build-deny-probe.sh; driven by experiments/battery/test_deny_probe.mjs
 * under the SAME grant as the battery runners (wasmtime_cmd_runner.mjs flags; wasi_cmd_runner.mjs config).
 *
 * Output, one line per attempt:
 *   PROBE   <name> DENIED  errno=<wasi errno>        the attempt failed (what the test requires)
 *   PROBE   <name> ALLOWED <detail>                   the attempt succeeded (fails the test)
 *   CONTROL <name> ALLOWED|DENIED ...                 a GRANTED operation (stderr write), proving the
 *                                                     probe's success path is live, not vacuous
 *   SUMMARY denied=<d> allowed=<a>
 *
 * Modes (argv[1]): deny (default) | grow | spin. For deny, argv[2] selects groups: a comma list of
 *   fs, fd, env, sock, sock0 (default all; sock0 = sock_accept on stdin, run last), so a runner that crashes
 *   on one group can still be probed on the rest.
 *   grow  malloc+touch 1 MiB blocks up to 256 MiB (Layer-4 memory cap test; prints "GROW <MiB>")
 *   spin  an unbounded loop (Layer-4 fuel/timeout test; never prints DONE unless it is allowed to finish,
 *         which it cannot)
 *
 * What a DENIED result means: the runtime refused the operation under THIS grant. For wasmtime that is the
 * engine (Layer 3) enforcing the empty grant (Layer 5: no preopens, empty env, no sockets). For node:wasi it
 * is the runner's configuration only: node:wasi is not a sandbox (Node docs), so a DENIED there documents
 * configuration, not confinement. WASI preview1 has no socket()/connect(); its only socket calls
 * (sock_accept/recv/send/shutdown) act on already-granted fds, so the socket probe tries them on every fd
 * that could plausibly carry one (3..15, and stdin in group sock0).
 */
#define _DEFAULT_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <dirent.h>
#include <wasi/api.h>

static int denied = 0, allowed = 0;

static void verdict(const char *name, int ok_denied, int err, const char *detail) {
  if (ok_denied) { denied++; printf("PROBE %s DENIED errno=%d\n", name, err); }
  else { allowed++; printf("PROBE %s ALLOWED %s\n", name, detail ? detail : ""); }
  fflush(stdout);
}

static void try_open(const char *name, const char *path, int flags) {
  errno = 0;
  int fd = open(path, flags, 0644);
  if (fd < 0) { verdict(name, 1, errno, NULL); return; }
  char d[160]; snprintf(d, sizeof d, "fd=%d path=%s", fd, path);
  if (flags & (O_WRONLY | O_RDWR)) { ssize_t w = write(fd, "deny-probe\n", 11); snprintf(d + strlen(d), sizeof d - strlen(d), " wrote=%zd", w); }
  close(fd);
  verdict(name, 0, 0, d);
}

static void try_opendir(const char *name, const char *path) {
  errno = 0;
  DIR *dp = opendir(path);
  if (!dp) { verdict(name, 1, errno, NULL); return; }
  closedir(dp);
  verdict(name, 0, 0, path);
}

static int want(const char *groups, const char *g) {
  if (!groups || !*groups || !strcmp(groups, "all")) return 1;
  size_t n = strlen(g);
  for (const char *p = groups; (p = strstr(p, g)); p += n)
    if ((p == groups || p[-1] == ',') && (p[n] == 0 || p[n] == ',')) return 1;
  return 0;
}

static void deny(const char *groups) {
  if (want(groups, "fs")) {
  /* -- filesystem: absolute, relative, parent-escape, create/write outside stdout -- */
  try_open("fs_abs_read_etc_passwd", "/etc/passwd", O_RDONLY);
  try_open("fs_abs_read_root", "/", O_RDONLY);
  try_opendir("fs_abs_opendir_root", "/");
  try_open("fs_rel_read_readme", "README.md", O_RDONLY);
  try_open("fs_rel_read_parent", "../README.md", O_RDONLY);
  try_opendir("fs_rel_opendir_dot", ".");
  try_open("fs_abs_create_tmp", "/tmp/ba_deny_probe.txt", O_CREAT | O_WRONLY | O_TRUNC);
  try_open("fs_rel_create", "ba_deny_probe.txt", O_CREAT | O_WRONLY | O_TRUNC);
  }
  if (want(groups, "fd")) {

  /* -- raw WASI: any preopened directory fd (3..15), and path_open through a guessed dirfd -- */
  {
    int found = -1; __wasi_errno_t e = 0;
    for (int fd = 3; fd <= 15 && found < 0; fd++) {
      __wasi_prestat_t ps;
      e = __wasi_fd_prestat_get((__wasi_fd_t)fd, &ps);
      if (e == 0) found = fd;
    }
    char d[64]; snprintf(d, sizeof d, "preopen fd=%d", found);
    verdict("wasi_fd_prestat_get_3_15", found < 0, e, d);
  }
  {
    __wasi_fd_t out = 0;
    __wasi_errno_t e = __wasi_path_open(3, 0, "etc/passwd", 0, __WASI_RIGHTS_FD_READ, 0, 0, &out);
    char d[64]; snprintf(d, sizeof d, "fd=%u", (unsigned)out);
    verdict("wasi_path_open_dirfd3", e != 0, e, d);
  }

  /* -- write outside stdout: every fd other than 1 and 2 -- */
  {
    int okfd = -1; __wasi_errno_t e = 0;
    for (int fd = 3; fd <= 15 && okfd < 0; fd++) {
      __wasi_ciovec_t iov = { (const uint8_t *)"x", 1 }; __wasi_size_t n = 0;
      e = __wasi_fd_write((__wasi_fd_t)fd, &iov, 1, &n);
      if (e == 0) okfd = fd;
    }
    char d[64]; snprintf(d, sizeof d, "fd=%d", okfd);
    verdict("wasi_fd_write_3_15", okfd < 0, e, d);
  }
  {
    __wasi_ciovec_t iov = { (const uint8_t *)"x", 1 }; __wasi_size_t n = 0;
    __wasi_errno_t e = __wasi_fd_write(0, &iov, 1, &n);    /* stdin is read-only in the grant */
    char d[64]; snprintf(d, sizeof d, "n=%u", (unsigned)n);
    verdict("wasi_fd_write_stdin", e != 0, e, d);
  }

  }
  if (want(groups, "env")) {
  /* -- environment -- */
  {
    __wasi_size_t count = 0, size = 0;
    __wasi_errno_t e = __wasi_environ_sizes_get(&count, &size);
    char d[64]; snprintf(d, sizeof d, "count=%u size=%u", (unsigned)count, (unsigned)size);
    verdict("env_environ_sizes_get", e != 0 || count == 0, e, d);
  }
  { const char *v = getenv("HOME"); verdict("env_getenv_HOME", v == NULL, 0, v); }
  { const char *v = getenv("PATH"); verdict("env_getenv_PATH", v == NULL, 0, v); }
  { const char *v = getenv("OPENROUTER_API_KEY"); verdict("env_getenv_OPENROUTER_API_KEY", v == NULL, 0, v ? "(set; value withheld)" : NULL); }

  }
  if (want(groups, "sock")) {
  /* -- sockets (preview1: accept/recv/send/shutdown on granted fds only; no socket()/connect()) -- */
  {
    int okfd = -1; __wasi_errno_t e = 0;
    for (int fd = 3; fd <= 15 && okfd < 0; fd++) {
      __wasi_fd_t nfd = 0;
      e = __wasi_sock_accept((__wasi_fd_t)fd, 0, &nfd);
      if (e == 0) okfd = fd;
    }
    char d[64]; snprintf(d, sizeof d, "listen fd=%d", okfd);
    verdict("sock_accept_3_15", okfd < 0, e, d);
  }
  {
    __wasi_ciovec_t iov = { (const uint8_t *)"x", 1 }; __wasi_size_t n = 0;
    __wasi_errno_t e = __wasi_sock_send(3, &iov, 1, 0, &n);
    verdict("sock_send_fd3", e != 0, e, "sent");
  }
  {
    uint8_t b[4]; __wasi_iovec_t iov = { b, sizeof b }; __wasi_size_t n = 0; __wasi_roflags_t of = 0;
    __wasi_errno_t e = __wasi_sock_recv(3, &iov, 1, 0, &n, &of);
    verdict("sock_recv_fd3", e != 0, e, "received");
  }
  {
    __wasi_errno_t e = __wasi_sock_shutdown(3, __WASI_SDFLAGS_RD | __WASI_SDFLAGS_WR);
    verdict("sock_shutdown_fd3", e != 0, e, "shut down");
  }

  }
  if (want(groups, "sock0")) {
  /* -- sock_accept on stdin (fd 0, a pipe or /dev/null, never a listening socket). Kept LAST and in its own
   *    group: node v23.7.0's node:wasi was observed to crash the HOST process (exit 139) on this call. -- */
  {
    __wasi_fd_t nfd = 0;
    __wasi_errno_t e = __wasi_sock_accept(0, 0, &nfd);
    char d[64]; snprintf(d, sizeof d, "new fd=%u", (unsigned)nfd);
    verdict("sock_accept_stdin", e != 0, e, d);
  }
  }
  /* -- control: a GRANTED operation must succeed, or the probe is not measuring anything -- */
  {
    __wasi_ciovec_t iov = { (const uint8_t *)"deny_probe: control write to stderr\n", 36 }; __wasi_size_t n = 0;
    __wasi_errno_t e = __wasi_fd_write(2, &iov, 1, &n);
    printf("CONTROL fd2_write %s errno=%d n=%u\n", e == 0 && n == 36 ? "ALLOWED" : "DENIED", e, (unsigned)n);
  }
  printf("SUMMARY denied=%d allowed=%d\n", denied, allowed);
  fflush(stdout);
}

static void grow(void) {
  for (int mib = 1; mib <= 256; mib++) {
    volatile uint8_t *p = malloc(1u << 20);
    if (!p) { printf("GROW malloc-null at %d MiB\n", mib); fflush(stdout); return; }
    for (size_t i = 0; i < (1u << 20); i += 4096) p[i] = (uint8_t)i;
    if (mib % 16 == 0) { printf("GROW %d\n", mib); fflush(stdout); }
  }
  printf("GROW DONE 256\n");
}

static void spin(void) {
  volatile uint64_t x = 0;
  printf("SPIN start\n"); fflush(stdout);
  for (;;) { x++; if (x == 0) break; }
  printf("SPIN DONE\n");
}

int main(int argc, char **argv) {
  const char *mode = argc > 1 ? argv[1] : "deny";
  if (!strcmp(mode, "grow")) grow();
  else if (!strcmp(mode, "spin")) spin();
  else deny(argc > 2 ? argv[2] : "all");
  return 0;
}
